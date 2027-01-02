//! The gauge cell of design/Gauge: bodies and moves, grip, chamfers, stiffness, a virtual measuring run against the
//! tolerances of the inspection plan, dust, time and price.

use std::collections::{BTreeMap, BTreeSet};
use std::f64::consts::PI;

use super::beams::{ALUMINIUM, Grid, P3, Section};
use super::motorcell::{Cell, margins, shapes, tell};
use crate::judge::{Finding, Worst, least, most, round};
use crate::physics::values::Dice;
use crate::table::{Design, Row, num, numbers};

pub fn run(d: &Design) -> Vec<Finding> {
    look_at(d, 4)
}

/// Every fault on a line of its own.
pub fn every(d: &Design) -> bool {
    tell(&look_at(d, usize::MAX))
}

fn look_at(d: &Design, limit: usize) -> Vec<Finding> {
    let c = Cell::of(d, "Gauge");
    let mut out = shapes(&c, d, "gauging", "gauge cell", false, limit).0;
    // a reader who looks at one result does not wait for the others
    let wants = |some: &[&str]| some.iter().any(|n| d.wants(&format!("gauging.{n}")));
    if wants(&["shelf"]) {
        out.push(shelf(&c, d));
    }
    if wants(&["hooks", "pull"]) {
        out.extend(super::hatches::run(&c, d, limit));
    }
    if wants(&["hold", "lock"]) {
        out.extend(hold(d));
    }
    if wants(&["edge_low", "edge_high", "sway", "quiet", "settle", "measure", "passed", "again", "lines", "twice"]) {
        out.extend(accuracy(&c, d));
    }
    if wants(&["push", "cutter", "axes", "dust"]) {
        out.extend(forces(&c, d));
    }
    if wants(&["pace", "list", "time", "parts_price", "saving"]) {
        out.extend(work(&c, d));
    }
    out.retain(|f| d.wants(&f.id));
    out
}

pub fn p(d: &Design, name: &str) -> f64 {
    d.rows("Gauge/inputs/process.csv").iter().find(|r| &r["name"] == name).map_or(f64::NAN, |r| r.f("value"))
}

/// The frame counts 1.5 times the weight and 100 N on each shelf panel.
fn shelf(c: &Cell, d: &Design) -> Finding {
    let stands = d.rows("Gauge/data/on_shelf.csv");
    let all: f64 = stands.iter().filter(|r| !r["name"].starts_with("parts in")).map(|r| r.f("kg")).sum();
    let own: f64 = c.parts.iter().map(|q| q.kg).sum();
    let light = d.rows("Frame/light.csv");
    let mut low = Worst::least();
    for q in d.json("data/frame_source.json").as_array().into_iter().flatten() {
        let v = |i: usize| q[i].as_f64().unwrap_or(f64::NAN);
        if !q[0].as_str().is_some_and(|n| n.starts_with("Shelf panel")) || (v(3) + v(6) - 1384.0).abs() > 1.0 {
            continue;
        }
        let here = |x: f64, y: f64| (v(1)..v(1) + v(4)).contains(&x) && (v(2)..v(2) + v(5)).contains(&y);
        let n: f64 = stands.iter().filter(|r| here(r.f("x"), r.f("y"))).map(|r| r.f("kg") * 9.81).sum();
        if n > 0.0 {
            let load = light.iter().find(|r| num(&r["id"]) == v(9)).map_or(f64::NAN, |r| r.f("load_N"));
            // what the table of feet forgets of the parts counts here as well
            let n = n * (own / all).max(1.0);
            low.see(load / (1.5 * n + 100.0), format!("panel {} carries {n:.0} N of the cell", v(9)));
        }
    }
    least(
        "gauging.shelf",
        "Load that the frame is designed for over the load of the cell, weakest shelf panel",
        low.value().map(|v| round(v, 2)),
        "x",
        0.98,
    )
    .worst(low.at)
    .basis("Frame/light.csv, with 1.5 times the weight and 100 N as for every machine")
}

// --- the parts

/// Length, width and thickness, kg, and whether it is steel.
#[derive(Clone, Copy)]
struct Size {
    mm: [f64; 3],
    kg: f64,
}

impl Size {
    fn new(mut mm: Vec<f64>, kg: f64) -> Option<Size> {
        mm.truncate(3);
        mm.sort_by(|a, b| b.total_cmp(a));
        (mm.len() == 3).then(|| Size { mm: [mm[0], mm[1], mm[2]], kg })
    }

    fn fits(&self, d: &Design) -> bool {
        let g = |n: &str| p(d, n);
        let [l, w, t] = self.mm;
        let box_ = |a: &str, b: &str, c: &str| l <= g(a) && w <= g(b) && t <= g(c);
        (box_("long_mm", "wide_mm", "thick_mm") || box_("long2_mm", "wide2_mm", "thick2_mm"))
            && self.kg <= g("heavy_kg")
            && l >= g("short_mm")
            && w >= g("slim_mm")
            && t >= g("thin_mm")
    }

    /// Lowest place of the jaws above the lower side.
    fn grip(&self) -> f64 {
        match self.mm[2] {
            t if t < 5.0 => t / 2.0,
            t if t < 8.0 => t - 1.8,
            t => (t * 0.4).clamp(4.0, 25.0),
        }
    }
}

/// Parts of the cutting list by name, with their finished size.
fn listed(d: &Design) -> BTreeMap<String, (Size, f64)> {
    let mut out = BTreeMap::new();
    for r in d.rows("Parts/cut_list.csv").iter() {
        let a = r.f("thickness_or_diameter_mm");
        let or = |v: f64| if v > 0.0 { v } else { a };
        let n = r.f("pieces").max(1.0);
        let Some(s) = Size::new(vec![a, or(r.f("width_mm")), or(r.f("length_mm"))], r.f("kg") / n) else {
            continue;
        };
        for name in r["for"].split(';') {
            out.entry(name.trim().to_string()).or_insert((s, n));
        }
    }
    out
}

/// Jobs of the plan of the line that are made here, with their names.
fn jobs(d: &Design) -> Vec<(String, Size)> {
    (d.rows("study/R51/parts/jobs.csv").iter())
        .filter(|r| &r["route"] != "supplier")
        .filter_map(|r| {
            let s = Size::new(numbers(&r["cargo_mm"], &['x']), r.f("piece_kg"))?;
            Some((r["i"].to_string(), s))
        })
        .collect()
}

// --- grip

/// Mean distance of a pad's points from its middle, m. wide, high: the area that touches.
fn middle(wide: f64, high: f64) -> f64 {
    let n = 40;
    let q = |i: usize, a: f64| (i as f64 + 0.5) / n as f64 * a - a / 2.0;
    (0..n).flat_map(|i| (0..n).map(move |j| q(i, wide).hypot(q(j, high)))).sum::<f64>() / (n * n) as f64 / 1000.0
}

fn hold(d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let rub = 2.0 * g("friction") * g("grip_N");
    let mut low = Worst::least();
    let all: Vec<Size> = jobs(d).into_iter().map(|j| j.1).chain(listed(d).into_values().map(|v| v.0)).collect();
    let mut seen = 0;
    for s in all.iter().filter(|s| s.fits(d)) {
        seen += 1;
        let [l, w, t] = s.mm;
        // the ring pushes at the far end. A thin part is also held beside its middle, while the ring runs over the middle
        let aside = if t < g("thin_below_mm") { 0.06f64.min(l / 4000.0) } else { 0.0 };
        let tilt = (g("ring_N") * l / 2000.0).max(aside * (g("ring_N") * 1.5 + s.kg * 9.81));
        let pad = if l < 48.0 { 10.0 } else { 44.0 };
        let has = rub * middle(pad, (t - s.grip()).min(60.0));
        // weight, start and push together use the friction up along the pad
        let along = s.kg * (9.81 + g("accel_ms2")) + g("ring_N");
        let use_ = (tilt / has).hypot(along / rub);
        low.see(1.0 / use_, format!("{l:.0} x {w:.0} x {t:.0} mm, {:.2} kg", s.kg));
    }
    let lead = g("lead_mm") / PI / g("screw_mm");
    vec![
        least(
            "gauging.hold",
            "Friction of the jaws over weight, start and the push of the cutter at the far end",
            low.value().map(|v| round(v, 2)),
            "x",
            1.2,
        )
        .worst(low.at)
        .basis(format!("{seen} sizes of parts, friction {}", g("friction"))),
        least(
            "gauging.lock",
            "Friction in the thread of the jaws over what keeps them shut without current",
            round(g("screw_mu") / lead, 2),
            "x",
            1.2,
        )
        .basis("lead 2 mm on 7 mm. The arm has a brake and the same kind of screw"),
    ]
}

// --- stiffness

mod spring {
    pub const RAIL15: f64 = 130e6; // as in turning.rs
    pub const MGN12H: f64 = 45e6; // small block with light preload. Makers give few numbers, taken low
    pub const MGN12C: f64 = 30e6;
    pub const TILT12C: f64 = 1.5e3; // Nm for one radian, from the same block
    pub const DRIVE_X: f64 = 14e6; // ball nut 1210, its bearing and a metre of screw
    pub const DRIVE_Y: f64 = 20e6; // the same for 1204
    pub const DRIVE_Z: f64 = 7e6; // own screw 8 x 2 with a cast nut
    pub const DRIVE_JAW: f64 = 5e6;
    pub const WRIST: f64 = 40e6; // one bearing 6005 across
    pub const WORM: f64 = 3e3; // Nm for one radian
    pub const PAD: (f64, f64) = (3.7e7, 1.3e7); // 1 mm of polyurethane on 20 x 44 mm, pressed and sheared
    pub const FOOT: f64 = 1.5e6;
}

struct Arm {
    grid: Grid,
    ball: (usize, P3),
    part: (usize, P3),
    /// Nodes that move with the carriage, and those that move with the arm.
    moved: [Vec<usize>; 2],
}

/// Bed, tool plate, column, arm, wrist and jaws as beams and springs, while the arm holds a part over the ball.
/// out: how far the arm stands out from its last place at the wall, mm.
fn frame(c: &Cell, kg: f64, out: f64, soft: f64) -> Arm {
    let m = |v: P3| v.map(|x| x / 1000.0);
    let k = |x: f64, y: f64, z: f64| [x * soft, y * soft, z * soft, 0.0, 0.0, 0.0];
    let mid = |n: &str| c.middle(n);
    let ball = c.bounds("Probe").1;
    let ball = [mid("Probe")[0], mid("Probe")[1], ball[2]];
    let tip = c.bounds("Jaw").0[2];
    let dz = ball[2] + 15.0 - tip; // jaws hold 25 mm above the lower side, the ball is 10 mm inside
    let z = |n: &str| {
        let v = mid(n);
        [v[0], v[1], v[2] + dz]
    };
    let y = |n: &str| {
        let v = z(n);
        [v[0], v[1] - out, v[2]]
    };
    let (bed, bar) = (mid("Bed"), mid("Tool plate bar"));
    let plate = mid("Tool plate");
    let front = mid("Foot 5");
    let mut at: Vec<P3> = vec![];
    let mut node = |p: P3| {
        at.push(m(p));
        at.len() - 1
    };
    let xc = mid("Column")[0];
    let base = node(bed);
    let edge = node([ball[0], bar[1], plate[2]]);
    let under = node([ball[0], ball[1], plate[2]]);
    let toe = node([ball[0], front[1], plate[2]]);
    let car = node(mid("Carriage"));
    let col_y = mid("Column")[1] + 14.0; // middle of plate and ribs together
    let foot = node([xc, col_y, c.bounds("Column").0[2]]);
    let (lo, hi) = (z("Z block")[2], z("Z block 2")[2]);
    let low = node([xc, col_y, lo]);
    let high = node([xc, col_y, hi]);
    let slide = node(z("Z slide"));
    let beam_z = c.bounds("Y base plate").1[2] + dz + 1.0;
    let cheek = node([xc, c.bounds("Arm rib").1[1] - 39.0, beam_z]);
    let full = node([xc, c.bounds("Y base plate").1[1], beam_z]);
    let ys = [y("Y block 2")[1], y("Y block")[1]];
    let (near, far) = (ys[0].max(ys[1]), ys[0].min(ys[1]));
    let n1 = node([xc, near, beam_z]);
    let n2 = node([xc, far, beam_z]);
    let hand = node(y("Y carriage"));
    let wrist = node(y("Wrist"));
    let palm = node(y("Gripper plate"));
    let j1 = node(y("Jaw carrier"));
    let j2 = node(y("Jaw carrier 2"));
    let half = 40.0; // half width of the part
    let mid_y = y("Wrist")[1];
    let t1 = node([xc + half + 7.0, mid_y, ball[2] + 25.0]);
    let t2 = node([xc - half - 7.0, mid_y, ball[2] + 25.0]);
    let part = node([xc, mid_y, ball[2] + 20.0]);
    let mut g = Grid::new(at);
    let (ux, uz) = ([1.0, 0.0, 0.0], [0.0, 0.0, 1.0]);
    g.tag = "feet";
    for n in 1..=6 {
        let name = if n == 1 { "Foot".to_string() } else { format!("Foot {n}") };
        let q = mid(&name);
        let on = if q[1] > bar[1] { base } else { toe };
        g.spring(None, on, m(q), k(spring::FOOT * 0.3, spring::FOOT * 0.3, spring::FOOT));
    }
    g.tag = "tool plate";
    g.rigid(base, edge);
    // 300 mm of the plate count, with two ribs
    let rib = c.bounds("Tool plate rib");
    let (t, h, w) = (0.012, (rib.1[2] - rib.0[2]) / 1000.0, 2.0 * (rib.1[0] - rib.0[0]) / 1000.0);
    let mut s = Section::bar(ALUMINIUM, 0.3, t);
    s.eiy = ALUMINIUM.0 * joined(&[(0.3, t, t / 2.0), (w, h, t + h / 2.0)]);
    s.kg += w * h * ALUMINIUM.2;
    g.beam(edge, under, &s, uz);
    g.beam(under, toe, &s, uz);
    g.tag = "X blocks and nut";
    for n in ["Carriage block", "Carriage block 2", "Carriage block 3", "Carriage block 4"] {
        g.spring(Some(base), car, m(mid(n)), k(0.0, spring::RAIL15, spring::RAIL15));
    }
    g.spring(Some(base), car, m(mid("X nut")), k(spring::DRIVE_X, 0.0, 0.0));
    g.tag = "column";
    g.rigid(car, foot);
    let mut s = Section::bar(ALUMINIUM, 0.16, 0.02);
    // its own z points along x: bending round it moves the column along y
    s.eiz = ALUMINIUM.0 * joined(&[(0.16, 0.02, 0.01), (0.024, 0.055, 0.0475)]);
    s.eiy = ALUMINIUM.0 * (0.02 * 0.16f64.powi(3) / 12.0 + 0.024 * 0.055 * 0.066f64.powi(2));
    g.beam(foot, low, &s, ux);
    g.beam(low, high, &s, ux);
    g.tag = "Z blocks and nut";
    for (n, on) in [("Z block", low), ("Z block 3", low), ("Z block 2", high), ("Z block 4", high)] {
        g.spring(Some(on), slide, m(z(n)), k(spring::RAIL15, spring::RAIL15, 0.0));
    }
    g.spring(Some(low), slide, m(z("Z nut")), k(0.0, 0.0, spring::DRIVE_Z));
    g.tag = "arm";
    g.rigid(slide, cheek);
    // ribs, cap and floor, then ribs, cap and base plate: closed tubes, so that they do not twist
    let (rib, cap) = ((0.02, 0.04, 0.02), (0.088, 0.008, 0.036));
    let mut s = Section::bar(ALUMINIUM, rib.0, rib.1);
    s.eiy = ALUMINIUM.0 * joined(&[rib, cap, (0.088, 0.006, 0.003)]);
    s.eiz = ALUMINIUM.0 * (rib.0 * rib.1 * 0.049f64.powi(2));
    s.gj = ALUMINIUM.1 * tube(0.098, 0.033, [0.008, 0.006, 0.01]);
    g.beam(cheek, full, &s, uz);
    s.eiy = ALUMINIUM.0 * joined(&[rib, cap, (0.108, 0.012, -0.006)]);
    s.eiz += ALUMINIUM.0 * 0.012 * 0.108f64.powi(3) / 12.0;
    s.gj = ALUMINIUM.1 * tube(0.098, 0.042, [0.008, 0.012, 0.01]);
    s.ea += ALUMINIUM.0 * 0.108 * 0.012;
    s.kg += 0.108 * 0.012 * ALUMINIUM.2;
    g.beam(full, n1, &s, uz);
    g.beam(n1, n2, &s, uz);
    g.tag = "Y blocks and nut";
    for n in ["Y block", "Y block 2", "Y block 3", "Y block 4"] {
        let q = y(n);
        let on = if (q[1] - near).abs() < 5.0 { n1 } else { n2 };
        g.spring(Some(on), hand, m(q), k(spring::MGN12H, 0.0, spring::MGN12H));
    }
    g.spring(Some(n1), hand, m(y("Y nut")), k(0.0, spring::DRIVE_Y, 0.0));
    g.tag = "wrist";
    g.rigid(hand, wrist);
    for n in ["Wrist bearing", "Wrist bearing 2"] {
        g.spring(Some(wrist), palm, m(y(n)), k(spring::WRIST, spring::WRIST, spring::WRIST * 0.4));
    }
    g.spring(Some(wrist), palm, m(y("Wrist wheel")), [0.0, 0.0, 0.0, 0.0, 0.0, spring::WORM * soft]);
    g.tag = "jaws";
    let r = spring::TILT12C * soft;
    let b = spring::MGN12C * soft;
    for (j, t, n) in [(j1, t1, "Jaw carrier"), (j2, t2, "Jaw carrier 2")] {
        g.spring(Some(palm), j, m(y(n)), [spring::DRIVE_JAW * soft, b, b, r, r, r]);
        g.beam(j, t, &Section::bar(ALUMINIUM, 0.044, 0.012), ux);
        let (a, s) = (spring::PAD.0 * soft, spring::PAD.1 * soft);
        let turn = |k: f64, a: f64, b: f64| k * (a * a + b * b) / 12.0;
        g.spring(Some(t), part, g.at[t], [a, s, s, turn(s, 0.02, 0.044), turn(a, 0.02, 0.0), turn(a, 0.044, 0.0)]);
    }
    // everything that is not a beam hangs on the nearest place of its group
    let mut hang = |group: &str, on: &[usize], skip: &[&str], by: P3| {
        for q in c.parts.iter().filter(|q| q.group == group && !skip.iter().any(|n| q.name.starts_with(n))) {
            let p = m(std::array::from_fn(|i| (q.lo[i] + q.hi[i]) / 2.0 + by[i]));
            let far = |i: usize| (0..3).map(|w| (g.at[i][w] - p[w]).powi(2)).sum::<f64>();
            let near = *on.iter().min_by(|a, b| far(**a).total_cmp(&far(**b))).unwrap();
            g.mass(near, p, q.kg, std::array::from_fn(|i| (q.hi[i] - q.lo[i]) / 1000.0));
        }
    };
    let loose = [
        "Dock",
        "Tray",
        "Filter",
        "Fan",
        "Control",
        "Housing",
        "Hatch",
        "Hose",
        "Foot",
        "Tool plate rib",
        "Lock",
        "Key",
        "Bridge",
        "Contact",
        "Spring",
    ];
    hang("base", &[base, under, toe], &loose, [0.0; 3]);
    hang("X", &[car, low, high], &["Column rib"], [0.0; 3]);
    hang("Z", &[slide, full], &["Arm rib", "Y base plate"], [0.0, 0.0, dz]);
    hang("Y", &[hand, wrist], &[], [0.0, -out, dz]);
    hang("Turn", &[toe], &[], [0.0; 3]);
    hang("Pad", &[edge], &[], [0.0; 3]);
    hang("C", &[palm], &[], [0.0, -out, dz]);
    hang("Jaw A", &[j1], &[], [0.0, -out, dz]);
    hang("Jaw B", &[j2], &[], [0.0, -out, dz]);
    let q = g.at[part];
    g.mass(part, q, kg, [0.08, 0.15, 0.05]);
    let on_arm = vec![hand, wrist, palm, j1, j2, t1, t2, part];
    let on_bed = [&[car, foot, low, high, slide, cheek, full, n1, n2][..], &on_arm].concat();
    Arm { grid: g, ball: (under, m(ball)), part: (part, m([xc, mid_y, ball[2]])), moved: [on_bed, on_arm] }
}

/// Second moment of rectangles that work as one: width, height and middle of each, m4.
fn joined(all: &[(f64, f64, f64)]) -> f64 {
    let area: f64 = all.iter().map(|q| q.0 * q.1).sum();
    let mid = all.iter().map(|q| q.0 * q.1 * q.2).sum::<f64>() / area;
    all.iter().map(|q| q.0 * q.1.powi(3) / 12.0 + q.0 * q.1 * (q.2 - mid).powi(2)).sum()
}

/// Twisting of a closed tube (Bredt): width, height, and thickness of top, bottom and sides, m4.
fn tube(w: f64, h: f64, t: [f64; 3]) -> f64 {
    4.0 * (w * h).powi(2) / (w / t[0] + w / t[1] + 2.0 * h / t[2])
}

impl Arm {
    /// How far the part moves against the tool, m.
    fn apart(&self, u: &[f64]) -> P3 {
        let (a, b) = (self.grid.moves(self.part.0, self.part.1, u), self.grid.moves(self.ball.0, self.ball.1, u));
        std::array::from_fn(|i| a[i] - b[i])
    }

    /// m for one newton between part and tool, each along its own way.
    fn gives(&self) -> P3 {
        std::array::from_fn(|w| {
            let mut f = vec![0.0; self.grid.size()];
            self.grid.load(self.part.0, self.part.1, w, 1.0, &mut f);
            self.grid.load(self.ball.0, self.ball.1, w, -1.0, &mut f);
            self.apart(&self.grid.solve(&f))[w].abs()
        })
    }

    /// m along each way while the shelf speeds up with 1 m/s2, the worst of three directions.
    fn shaken(&self) -> P3 {
        let mut out = [0.0f64; 3];
        for w in 0..3 {
            let v = self.apart(&self.grid.solve(&self.grid.shaken(w)));
            (0..3).for_each(|i| out[i] = out[i].max(v[i].abs()));
        }
        out
    }

    /// Time in s until part and ball are calm within um after one of the two axes stops with a, and the first swing in um.
    fn calm(&self, a: f64, damping: f64, um: f64) -> (f64, f64) {
        let all = self.grid.modes();
        let mut worst = (0.0f64, 0.0f64);
        for way in 0..2 {
            let mut f = self.grid.shaken(way);
            (0..f.len()).filter(|i| !self.moved[way].contains(&(i / 6))).for_each(|i| f[i] = 0.0);
            // a mode holds this much of the bend of the stop, and lets it swing out
            let swings: Vec<(f64, f64)> = all
                .iter()
                .map(|(w, s)| {
                    let push: f64 = s.iter().zip(&f).map(|(a, b)| a * b).sum::<f64>() * a / w / w;
                    (*w, self.apart(s)[way].abs() * push.abs() * 1e6)
                })
                .collect();
            let left = |t: f64| swings.iter().map(|(w, x)| x * (-damping * w * t).exp()).sum::<f64>();
            let t = (0..400).map(|i| i as f64 / 100.0).find(|t| left(*t) <= um).unwrap_or(f64::NAN);
            worst = (worst.0.max(t), worst.1.max(left(0.0)));
        }
        worst
    }

    /// Slowest vibration that moves the part against the tool, 1/s.
    fn slowest(&self) -> f64 {
        let all = self.grid.modes();
        let most = |s: &[f64]| self.apart(s).iter().map(|v| v.abs()).fold(0.0, f64::max);
        let top = all.iter().map(|(w, s)| most(s) / w).fold(0.0, f64::max);
        all.iter().find(|(w, s)| most(s) / w > 0.2 * top).map_or(f64::NAN, |m| m.0)
    }
}

/// Stiffness and vibrations, for people who change the design.
pub fn stiff(d: &Design) {
    let c = Cell::of(d, "Gauge");
    for (kg, out) in [(4.0, 320.0), (4.0, 160.0), (0.3, 160.0), (0.3, 0.0)] {
        let a = frame(&c, kg, out, 1.0);
        let um = |v: P3| v.map(|x| format!("{:.2}", x * 1e6)).join(" ");
        println!(
            "{kg} kg, arm out {out:.0}: um/N {}, um at 0.1 m/s2 {}",
            um(a.gives()),
            um(a.shaken().map(|v| v / 10.0))
        );
        for (w, s) in a.grid.modes().iter().take(5) {
            let v = a.apart(s);
            let (names, size) = (a.grid.shares(s), v.map(|x| format!("{:.2}", x)).join(" "));
            let names: Vec<_> = names.iter().take(4).map(|n| format!("{} {:.0} %", n.0, n.1 * 100.0)).collect();
            println!("    {:.0} Hz, moves {size}: {}", w / 2.0 / PI, names.join(", "));
        }
    }
}

// --- accuracy

/// The two linear ways that measure: the arm with its scale near the part, the carriage with its scale at the bed.
#[derive(Clone, Copy, PartialEq)]
enum Way {
    Arm,
    Bed,
}

/// One sigma in um of a measured diameter, from a virtual measuring run. shake: um of a touch in the quiet time.
fn virtual_run(d: &Design, dia: f64, way: Way, shake: f64, bad: f64, dice: &mut Dice) -> Vec<f64> {
    let g = |n: &str| p(d, n);
    let n = (g("touches") / 2.0).max(1.0) as usize;
    let tilt =
        if way == Way::Arm { g("pitch_urad") * g("lever_y_mm") } else { g("yaw_urad") * g("lever_x_mm") } / 1000.0;
    let (probe, scale, rough) = (g("probe_um"), g("scale_um"), g("rough_um"));
    let (master, drift, warm, room) = (g("master_um"), g("drift_um") * g("minutes"), g("warm_K"), g("room_K"));
    (0..4000)
        .map(|_| {
            // one side: the mean of its touches
            let mut side = |rough: f64, n: usize| {
                (0..n)
                    .map(|_| {
                        probe * dice.normal()
                            + scale * dice.normal()
                            + rough * dice.normal()
                            + shake * (2.0 * dice.roll() - 1.0)
                    })
                    .sum::<f64>()
                    / n as f64
            };
            let part = side(rough, n) + side(rough, n);
            let ring = side(rough * 0.2, 3 * n) + side(rough * 0.2, 3 * n);
            // aluminium against the steel of the ring, um on this diameter
            let heat = dia * (23.0e-3 * warm * dice.normal() + 11.5e-3 * 0.1 * room * dice.normal());
            bad * (part - ring + master * dice.normal() + tilt * dice.normal() + drift * dice.normal() + heat)
        })
        .collect()
}

fn sigma(v: &[f64]) -> f64 {
    let mean = v.iter().sum::<f64>() / v.len() as f64;
    (v.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / v.len() as f64).sqrt()
}

/// Share below z of a normal distribution (Abramowitz and Stegun 26.2.17).
fn below(z: f64) -> f64 {
    let t = 1.0 / (1.0 + 0.2316419 * z.abs());
    let q = [0.31938153, -0.356563782, 1.781477937, -1.821255978, 1.330274429];
    let s: f64 = q.iter().enumerate().map(|(i, a)| a * t.powi(i as i32 + 1)).sum();
    let tail = s * (-z * z / 2.0).exp() / (2.0 * PI).sqrt();
    if z > 0.0 { 1.0 - tail } else { tail }
}

/// For a tolerance and an error of measuring: share of good parts that a person must look at again, and share of bad ones
/// among those that pass.
fn judged(d: &Design, wide_um: f64, error: f64) -> (f64, f64) {
    let own = wide_um / p(d, "spread");
    let edge = wide_um / 2.0 - p(d, "guard") * error;
    if edge <= 0.0 {
        return (1.0, 0.0);
    }
    let (mut good, mut back, mut pass, mut wrong) = (0.0, 0.0, 0.0, 0.0);
    for i in 0..1200 {
        let z = -6.0 + (i as f64 + 0.5) / 100.0;
        let (x, w) = (z * own, (-z * z / 2.0).exp());
        let through = below((edge - x) / error) - below((-edge - x) / error);
        pass += w * through;
        if x.abs() <= wide_um / 2.0 {
            good += w;
            back += w * (1.0 - through);
        } else {
            wrong += w * through;
        }
    }
    (back / good, wrong / pass)
}

/// What a line of the inspection plan needs: a bore, an outside size, a depth or a flat face.
fn kind(tool: &str) -> &'static str {
    match tool {
        t if t.contains("inner micrometer") || t.contains("bore gauge") || t.contains("plug gauge") => "bore",
        t if t.contains("outside micrometer") => "outside",
        t if t.contains("depth micrometer") => "depth",
        t if t.contains("dial indicator") || t.contains("height gauge") => "flat",
        _ => "",
    }
}

/// Minutes of the plan that the cell takes over, all minutes, mean share that comes back and worst share of bad ones.
struct Taken {
    minutes: f64,
    lines: usize,
    all: f64,
    back: f64,
    wrong: Worst,
}

fn plan(d: &Design, error: &dyn Fn(&str, f64, bool) -> f64) -> Taken {
    let parts = listed(d);
    let reach = d.rows("Gauge/data/parts_in_reach.csv");
    let taken: BTreeSet<&str> =
        reach.iter().filter(|r| &r["kind"] == "job" && &r["takes"] == "yes").map(|r| &r["part"]).collect();
    let jobs = d.rows("Gauge/data/jobs.csv");
    let ours: BTreeSet<&str> =
        jobs.iter().filter(|r| taken.contains(&r["part"])).flat_map(|r| r["inspected"].split_whitespace()).collect();
    let mut out = Taken { minutes: 0.0, lines: 0, all: 0.0, back: 0.0, wrong: Worst::most() };
    for r in d.rows("Parts/inspection.csv").iter() {
        let min = r.f("minutes");
        out.all += min;
        let what = kind(&r["tool"]);
        let name = &r["part"];
        let short = ["own_", "units_", "feeds_"].iter().find_map(|q| name.strip_prefix(q)).unwrap_or(name);
        let Some((s, _)) = parts.get(name).or(parts.get(short)) else { continue };
        let wide = (r.f("upper_mm") - r.f("lower_mm")) * 1000.0;
        let dia = r.f("size");
        if !ours.contains(&r["no"])
            || what.is_empty()
            || !s.fits(d)
            || wide <= 0.0
            || (what == "bore" && dia < p(d, "ball_least_mm"))
        {
            continue;
        }
        let e = error(what, dia, s.mm[0] <= 160.0);
        let (back, wrong) = judged(d, wide, e);
        if back > p(d, "taken_again") {
            continue;
        }
        out.lines += 1;
        out.minutes += min;
        out.back += back;
        out.wrong.see(wrong * 1e6, format!("{name}: {} within {wide:.0} um", &r["what"]));
    }
    out.back /= out.lines.max(1) as f64;
    out
}

fn accuracy(c: &Cell, d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    // the arm as far out as it ever measures, springs at 85 %
    let mut shake = [0.0f64; 3];
    let mut slow = Worst::least();
    let mut gives = [0.0f64; 3];
    let mut calm = (0.0f64, 0.0f64);
    for (kg, out) in [(g("heavy_kg"), 250.0), (0.3, 160.0)] {
        let a = frame(c, kg, out, 0.85);
        let (s, v) = (a.shaken(), a.gives());
        (0..3).for_each(|i| {
            shake[i] = shake[i].max(s[i]);
            gives[i] = gives[i].max(v[i]);
        });
        let q = a.calm(g("touch_ms2"), 0.02, 0.2);
        calm = (calm.0.max(q.0), calm.1.max(q.1));
        slow.see(a.slowest() / 2.0 / PI, format!("{kg} kg, {out:.0} mm out"));
    }
    let quiet = g("quiet_mms2") / 1000.0;
    let mut calm_at = Worst::least();
    for (line, file) in [("whole line", "data/frame_sway.csv"), ("first line", "data/frame_sway_first.csv")] {
        for r in d.rows(file).iter().filter(|r| &r["machine"] == "Gauge") {
            let usual = r.f("usual_mm_s2");
            let at = format!("{line}, {} joints of the frame, {usual} mm/s2", &r["joints"]);
            calm_at.see(g("quiet_mms2") / usual, at);
        }
    }
    let um = |w: usize| shake[w] * quiet * 1e6;
    let hz = slow.value().unwrap_or(f64::NAN);

    // chamfer: 3 mm of cone, the edge 2.7 mm beside its middle, and what the first piece shifts it
    let mut dice = Dice::new(11);
    let side = cut(d, true).1 * gives[0].max(gives[1]) * 1000.0;
    let lever = g("long2_mm") / 2.0 * g("angle_deg").to_radians();
    let mut v: Vec<f64> = (0..100_000)
        .map(|_| {
            let mut flat = |a: f64| (2.0 * dice.roll() - 1.0) * a;
            let off = flat(g("find_mm"))
                + flat(g("first_mm"))
                + flat(g("sides_mm"))
                + flat(g("path_mm"))
                + flat(lever)
                + flat(g("runout_mm"));
            g("cone_mm") - g("beside_mm") + g("aim_mm") - g("edge_mm") + off - side
                + (flat(0.5) + 0.5) * g("ring_worn_mm")
        })
        .collect();
    v.sort_by(f64::total_cmp);

    // one sigma by kind of size. A bore of 5 to 60 mm: the warmth grows with the size
    let mut table = BTreeMap::new();
    for way in [Way::Arm, Way::Bed] {
        for dia in [5.0, 60.0] {
            let s = sigma(&virtual_run(d, dia, way, um(if way == Way::Arm { 1 } else { 0 }), 1.0, &mut dice));
            table.insert((way == Way::Arm, dia as i64), s);
        }
    }
    let error = |what: &str, dia: f64, short: bool| -> f64 {
        let (a, b) = (table[&(short, 5)], table[&(short, 60)]);
        match what {
            "depth" => g("z_um").hypot(um(2)).hypot(g("rough_um")),
            "flat" => g("flat_um").hypot(um(2)).hypot(g("rough_um")),
            _ => (a * a + (b * b - a * a) * ((dia * dia - 25.0) / 3575.0).max(0.0)).sqrt(),
        }
    };
    let mut run = virtual_run(d, 22.0, Way::Arm, um(1), 1.0, &mut dice);
    run.iter_mut().for_each(|x| *x = x.abs());
    run.sort_by(f64::total_cmp);
    let t = plan(d, &error);
    let half = plan(d, &|k, a, s| 2.0 * error(k, a, s));
    vec![
        least("gauging.edge_low", "Smallest chamfer, 999 of 1000 are wider", round(v[100], 2), "mm", g("edge_low_mm"))
            .worst(format!("the cut pushes the arm {:.0} um aside", side * 1000.0))
            .basis("touches, first piece, straightness of the edge, path, angle, wear of the ring and runout, 100,000 draws"),
        most("gauging.edge_high", "Widest chamfer, 999 of 1000 are smaller", round(v[99_899], 2), "mm", g("edge_high_mm"))
            .basis("the same draws. The drawings ask for 0.3 mm"),
        most(
            "gauging.sway",
            "Movement between part and ball in the quiet time",
            round(shake[..2].iter().fold(0.0f64, |a, b| a.max(*b)) * quiet * 1e6, 2),
            "um",
            0.6,
        )
        .worst(format!("slowest vibration {hz:.0} Hz with {}", slow.at))
        .basis("tool plate, column, arm, wrist and jaws as beams and springs, springs at 85 %")
        .note("While a neighbour starts hard the cell waits"),
        least("gauging.quiet", "Shaking at which the cell waits over the usual shaking of its shelf", calm_at.value().map(|v| round(v, 1)), "x", 3.0)
            .worst(calm_at.at)
            .basis("beam model of the frame, data/frame_sway.csv and frame_sway_first.csv, with half of the machines at work and a move of each every 6 s"),
        most("gauging.settle", "Time until the arm is calm before a touch", round(calm.0, 2), "s", g("settle_s"))
            .worst(format!("{:.1} um at the stop", calm.1))
            .basis("all vibrations that the stop of an axis wakes, 2 % damping, down to 0.2 um"),
        most("gauging.measure", "Error of a measured bore of 22 mm, 19 of 20 times", round(run[run.len() * 95 / 100], 1), "um", 2.6)
            .basis("virtual measuring run against a master ring, 4,000 draws. Limit: a fifth of H6")
            .note("The probe has not been built. Trial P24 measures a ring 25 times"),
        most("gauging.passed", "Bad ones among a million sizes that pass", t.wrong.value().map(|v| round(v, 0)), "per million", 135.0)
            .worst(t.wrong.at.clone())
            .basis("every line of Parts/inspection.csv that the cell takes, with 2,700 bad ones in a million made. Limit: one in twenty of them"),
        most("gauging.again", "Good sizes that a person must measure again", round(100.0 * t.back, 1), "%", 6.0)
            .basis("the cell passes only what is inside the limits by 1.5 sigma"),
        least("gauging.lines", "Share of the minutes of the inspection plan that the cell takes over", round(100.0 * t.minutes / t.all, 1), "%", 30.0)
            .worst(format!("{} lines, {:.1} of {:.1} h", t.lines, t.minutes / 60.0, t.all / 60.0))
            .basis("sizes that a list of moves touches on a part that the cell takes, and fewer than 12 % of good ones back"),
        least(
            "gauging.twice",
            "What is left of that if the cell measures twice as badly as calculated",
            round(100.0 * half.minutes / t.minutes, 0),
            "%",
            15.0,
        )
        .worst(format!("{} lines", half.lines))
        .basis("the same count with every error doubled. The edges do not depend on it"),
    ]
}

// --- forces

/// Power in W, force along the edge and force that lifts the part, N, while an edge is cut.
fn cut(d: &Design, steel: bool) -> (f64, f64, f64) {
    let g = |n: &str| p(d, n);
    let m = if steel { "steel" } else { "alu" };
    let area = (g("cone_mm") - g("beside_mm")).powi(2) / 2.0;
    let power = g(&format!("press_{m}")) * area * g(&format!("feed_{m}")) / 1000.0;
    // the chip is cut at the height of the ring, where the cone is 2.7 to 3 mm in radius
    let speed = 2.0 * PI * g("cone_mm") / 1000.0 * g(&format!("rpm_{m}")) / 60.0;
    let force = power / speed;
    (power, force, 0.6 * force * 0.5f64.sqrt())
}

fn forces(c: &Cell, d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let (mut lift, mut turn, mut dust) = (Worst::least(), Worst::least(), Worst::least());
    let own = d.rows("Motors/data/motors.csv");
    let m36 = own.iter().find(|r| &r["motor"] == "M36").map_or(String::new(), |r| r["curve_unlucky"].to_string());
    let curve: Vec<(f64, f64)> =
        m36.split_whitespace().filter_map(|q| q.split_once(':')).map(|(a, b)| (num(a), num(b))).collect();
    let has = |rpm: f64| {
        (curve.windows(2).find(|w| rpm <= w[1].0))
            .map_or(0.0, |w| w[0].1 + (w[1].1 - w[0].1) * (rpm - w[0].0) / (w[1].0 - w[0].0))
    };
    for (steel, name) in [(false, "aluminium"), (true, "steel")] {
        let m = if steel { "steel" } else { "alu" };
        let (power, force, up) = cut(d, steel);
        lift.see(g("ring_N") / up, format!("{name}: {up:.2} N up, {force:.2} N along"));
        let rpm = g(&format!("rpm_{m}"));
        // each edge cuts for a sixth of a turn, never two at once: with four edges the peak is one and a half times the mean
        let need = power / (rpm * PI / 30.0) * 6.0 / g("teeth");
        turn.see(has(rpm) / need, format!("{name}: {:.1} mNm at {rpm:.0} rpm", need * 1000.0));
        let mm3 = (g("cone_mm") - g("beside_mm")).powi(2) / 2.0 * g(&format!("feed_{m}"));
        let mm3 = mm3.max(g("brush_mm3") / g("brush_s"));
        let air = mm3 * if steel { 7.85e-3 } else { 2.7e-3 } / (g("suction_m3h") / 3600.0);
        dust.see(g("dust_limit") / air, format!("{name}: {air:.2} g/m3"));
    }
    let low = margins(c, d, &|a| match a.name.as_str() {
        "X" | "Y" | "Z" => (g("ring_N") + 2.0, g("heavy_kg"), None),
        "Grip" => (2.0 * g("grip_N"), 0.0, None),
        "Pad" => (60.0, 0.0, None),
        // the middle of a part lies up to 8 mm beside the line of the pads
        "Turn" => (g("heavy_kg") * 9.81 * 0.008, 0.0, Some(0.02)),
        "C" => (g("ring_N") * 0.16, 0.0, Some(0.05)),
        _ => (0.0, 0.0, None),
    });
    vec![
        least("gauging.push", "Spring that holds the ring on the part over the lift of the cut", lift.value().map(|v| round(v, 1)), "x", 1.5)
            .worst(lift.at)
            .basis("chip of 0.3 x 0.3 mm, cutting pressure for very thin chips"),
        least("gauging.cutter", "Torque of an unlucky own motor over the peak of the cut", turn.value().map(|v| round(v, 1)), "x", 2.0)
            .worst(turn.at)
            .basis(format!("motor M36, cone with {:.0} edges", g("teeth"))),
        least("gauging.axes", "Torque of an unlucky own motor over the hardest move of each axis", low.value(), "x", 1.3)
            .worst(low.at)
            .basis("masses of data/parts.csv with 4 kg in the jaws, curves of design/Motors/data/motors.csv"),
        least("gauging.dust", "Limit for dust in the hose over what the cutter and the brush make", dust.value().map(|v| round(v, 0)), "x", 10.0)
            .worst(dust.at)
            .basis(format!("a quarter of the lowest amount of aluminium dust that can explode, 30 g/m3: NFPA 91, 4.2.3. {:.0} m3/h", g("suction_m3h")))
            .note("Aluminium and steel have a filter cassette and a brush of their own, a pin tells the control which one is in"),
    ]
}

// --- time and price

/// Price of the cell in US$ with freight and reserve, and that of what it wears out for one line.
pub fn cost(d: &Design) -> (f64, f64) {
    let more = d.rows("Gauge/inputs/more.csv");
    let (metal, shops) = super::cost::blanks(d, "Gauge");
    let mut parts = metal + shops;
    for r in d.rows("Gauge/data/parts.csv").iter().filter(|r| &r["make"] == "buy") {
        parts += r.f("usd").max(0.0);
    }
    let sum = |how: &str| more.iter().filter(|r| &r["how"] == how).map(|r| r.f("pieces") * r.f("usd")).sum::<f64>();
    // freight, duty and spares of 10.5 % and the reserve of 20 %, as for the line
    let whole = super::first_line::CELL;
    ((parts + sum("cell")) * whole, sum("line") * whole)
}

/// Which part of the list each job of the plan is: its number in the study, and the name in data/jobs.csv.
fn names(d: &Design) -> BTreeMap<String, String> {
    let mut own: BTreeMap<(String, String), String> = BTreeMap::new();
    let files = d.of_machines(r"^parts\.csv$").into_iter().chain([("SYSTEM".into(), "Frame/parts.csv".into())]);
    for (machine, file) in files {
        for r in d.rows(&file).iter() {
            for id in r["ids"].split_whitespace() {
                let short = if machine == "SYSTEM" { "Frame" } else { &machine };
                own.insert((machine.clone(), id.to_string()), format!("{short}_{}", &r["no"]));
            }
        }
    }
    (d.rows("study/R51/parts/jobs.csv").iter())
        .filter_map(|r| {
            let id = r["part"].rsplit('/').next()?.trim();
            let find = |id: &str| own.get(&(r["module"].to_string(), id.to_string()));
            let name = find(id).or_else(|| find(id.split('#').next()?))?;
            Some((r["i"].to_string(), name.clone()))
        })
        .collect()
}

/// Seconds that a list of moves takes at least: every way with the soft start of the control program, cuts at their feed, a rest at each touch.
/// What the program waits for between two steps comes on top.
fn shortest(c: &Cell, d: &Design, list: &[&Row], steel: bool) -> f64 {
    const SHARE: f64 = 0.9; // of speed and start in axes.csv that the control program uses
    const FEEL: f64 = 8.0; // mm/s, down beside the ball and towards it
    let g = |n: &str| p(d, n);
    let edge = if steel { g("feed_steel") } else { g("feed_alu") };
    let (rest, least, next, hole) = (g("settle_s") + g("read_s"), g("row_s"), g("next_s"), g("feed_hole"));
    let mut at = c.home();
    let (mut sum, mut last) = (0.0, "");
    for r in list {
        let what = &r["what"];
        let to = c.values(&r["to"]);
        let ways: Vec<(usize, f64)> = to.iter().map(|(k, v)| (*k, (v - at[*k]).abs())).collect();
        to.iter().for_each(|(k, v)| at[*k] = *v);
        if what.starts_with("touches") {
            sum += rest;
        }
        if ways.iter().all(|w| w.1 == 0.0) {
            continue;
        }
        let far = ways.iter().filter(|w| ["X", "Y", "Z"].contains(&c.axes[w.0].name.as_str()));
        let far = far.map(|w| w.1 * w.1).sum::<f64>().sqrt();
        if what == "along the edge" {
            sum += far / edge + if last == what { 0.0 } else { next };
        } else {
            let soft = |(k, way): &(usize, f64)| {
                let a = &c.axes[*k];
                (1.875 * way / (SHARE * a.speed)).max((5.7735 * way / (SHARE * a.accel)).sqrt())
            };
            let slow = match what {
                w if &r["station"] == "probe" && (w.starts_with("down") || w.starts_with("touches")) => far / FEEL,
                "into the hole" => far / hole,
                _ => 0.0,
            };
            sum += ways.iter().map(soft).fold(least.max(slow), f64::max) + next;
        }
        last = what;
    }
    sum
}

fn work(c: &Cell, d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let parts = d.rows("Gauge/data/jobs.csv");
    let mut slow = Worst::most();
    let moves = d.rows("Gauge/data/worst_moves.csv");
    let mut hard: Vec<&str> = moves.iter().map(|m| &m["motor"]).collect();
    hard.dedup();
    for name in hard {
        let told = parts.iter().find(|r| &r["list"] == name).map_or(f64::NAN, |r| r.f("cell_s"));
        let list: Vec<&Row> = moves.iter().filter(|m| &m["motor"] == name).collect();
        let played = shortest(c, d, &list, name.ends_with('s'));
        slow.see(played / told, format!("{name}: at least {played:.0} s, {told:.0} s in the list"));
    }

    // every job that the cell takes, found again in the list of the parts
    let known: BTreeMap<&str, &Row> = parts.iter().map(|r| (&r["part"], r)).collect();
    let name = names(d);
    let extra = 3.0 * g("look_s") + g("puff_s");
    let (mut n, mut s, mut wrong) = (0.0, 0.0, vec![]);
    let mut pieces: BTreeMap<&str, f64> = BTreeMap::new();
    for r in d.rows("Gauge/data/parts_in_reach.csv").iter().filter(|r| &r["kind"] == "job" && &r["takes"] == "yes") {
        n += 1.0;
        // the small added parts of the plan have a number, but no name in the study
        let Some(part) = name.get(&r["name"]) else {
            s += r.f("cell_s");
            continue;
        };
        let Some(row) = known.get(part.as_str()).filter(|q| &q["takes"] != "no") else {
            wrong.push(format!("{part} has no list of moves"));
            continue;
        };
        let time = row.f("cell_s") + extra;
        s += time;
        let count = pieces.entry(&row["part"]).or_default();
        *count += 1.0;
        if (time - r.f("cell_s")).abs() > 0.06 || *count > row.f("line") {
            wrong.push(format!("{part}: {time:.0} s, {count} pieces"));
        }
    }
    let list = d.rows("Gauge/data/work.csv");
    let told = (list.iter().find(|r| &r["work"] == "jobs of the plan"))
        .map_or((0.0, 0.0), |r| (r.f("pieces"), r.f("pieces") * r.f("cell_s")));
    let off = 100.0 * (wrong.len() as f64 / n + (told.0 / n - 1.0).abs() + (told.1 / s - 1.0).abs());
    let first = wrong.first().map_or(String::new(), |w| format!(", {w}"));
    let all: f64 = list.iter().map(|r| r.f("pieces") * r.f("cell_s")).sum();
    let days = all / 3600.0 / 24.0 / g("ready");
    let cases = d.rows("Gauge/data/saving.csv");
    let case = |n: &str| cases.iter().find(|r| r["case"].starts_with(n));
    let line = case("gauge").map_or(f64::NAN, |r| r.f("days_p95"));
    let (cell, wear) = cost(d);
    let pay = |n: &str| case(n).map_or(f64::NAN, |r| r.f("pay_usd"));
    let saves = pay("by hand") - pay("gauge") - wear;
    vec![
        most(
            "gauging.pace",
            "Shortest time of the hardest lists, played again, over the time in the list of the parts",
            slow.value().map(|v| round(v, 2)),
            "x",
            1.0,
        )
        .worst(slow.at)
        .basis("data/worst_moves.csv with soft starts, the feeds of the cuts and a rest at each touch. What the control program waits for comes on top"),
        most(
            "gauging.list",
            "Difference between the work list and the same work counted again",
            round(off, 2),
            "%",
            1.0,
        )
        .worst(format!("{n:.0} jobs, {:.0} h{first}", s / 3600.0))
        .basis("each job by the name of its part in data/jobs.csv, against data/work.csv"),
        most("gauging.time", "Days that the cell works for one line", round(days, 1), "days", line)
            .worst(format!("{:.0} h of work, ready {:.0} % of the time", all / 3600.0, 100.0 * g("ready")))
            .basis("limit: days in which a line is built, 19 times of 20, data/saving.csv"),
        most("gauging.parts_price", "Price of the parts of the cell", round(cell, 0), "US$", 4200.0)
            .basis("data/parts.csv and inputs/more.csv, with freight and 20 % reserve")
            .note("It replaces no bought part, so it comes on top of the parts of a line (finding F111)"),
        least("gauging.saving", "Pay that one line saves over the price of the cell", round(saves / cell, 2), "x", 1.0)
            .worst(format!("US${saves:.0} for each line against US${cell:.0}"))
            .basis(
                "plan of the line with faults, data/saving.csv. Cutters, brushes and filters of a line are taken off",
            ),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_square_pad_has_the_mean_distance_of_the_book() {
        // 0.3826 of the side
        assert!((middle(10.0, 10.0) * 100.0 - 0.3826).abs() < 0.002);
        assert!((middle(30.0, 0.01) * 1000.0 - 7.5).abs() < 0.02);
    }

    #[test]
    fn the_normal_distribution_is_right() {
        assert!((below(1.96) - 0.975).abs() < 1e-4 && (below(-1.0) - 0.158_655).abs() < 1e-5);
    }

    #[test]
    fn a_perfect_gauge_sends_nothing_back() {
        let d = Design::here();
        let (back, wrong) = judged(&d, 20.0, 0.001);
        assert!(back < 1e-3 && wrong < 1e-5, "{back} {wrong}");
        // a bad one sends more back, and a worse gauge never lets fewer bad ones through at the same guard
        assert!(judged(&d, 20.0, 3.0).0 > judged(&d, 20.0, 1.0).0);
    }

    #[test]
    fn two_equal_layers_are_one_beam() {
        assert!((tube(0.05, 0.05, [0.001; 3]) / (0.05f64.powi(3) * 0.001) - 1.0).abs() < 1e-9);
        assert!(
            (joined(&[(0.1, 0.01, 0.005), (0.1, 0.01, 0.015)]) / (0.1 * 0.02f64.powi(3) / 12.0) - 1.0).abs() < 1e-9
        );
    }

    #[test]
    fn a_softer_arm_moves_more() {
        let c = Cell::of(&Design::here(), "Gauge");
        let (a, b) = (frame(&c, 1.0, 160.0, 1.0), frame(&c, 1.0, 160.0, 0.5));
        assert!((0..3).all(|i| b.gives()[i] > a.gives()[i]));
        assert!(b.grid.modes()[0].0 < a.grid.modes()[0].0);
    }
}
