//! Does the mill cell chatter? Its frame as beams and springs, its cutter in the holder, and the depth of cut at which the
//! waves that one tooth leaves make the next tooth swing harder.
//!
//! The limit comes from the averaged cut of Altintas and Budak for a cutter that swings in two directions, tested with the
//! curve of Nyquist, because the flank that rubs on the waves damps more the deeper the cut is. That damping and its size
//! come from Tyler, Troutman and Schmitz, Precision Engineering 46 (2016) 73-80. `play` runs the same cut tooth by tooth in
//! time and must agree. Positions of the parts are read from design/Mill/data.

use std::f64::consts::{FRAC_1_SQRT_2, PI};

use super::beams::{ALUMINIUM, CARBIDE, Grid, MINERAL, P3, STEEL, Section};
use super::motorcell::Cell;
use crate::judge::{Finding, Worst, least, most};
use crate::table::{Design, Row};

/// Assumed, no source for these small parts. Trial P17 measures them with a hammer.
pub struct Guess {
    pub damping: f64, // of critical, all vibrations
    pub soft: f64,    // factor on all springs
}

pub const USUAL: Guess = Guess { damping: 0.025, soft: 1.0 };
pub const UNLUCKY: Guess = Guess { damping: 0.02, soft: 0.85 };

/// Springs in N/m.
pub mod spring {
    pub const RAIL20: (f64, f64) = (187e6, 187e6); // one block: away from the rail, sideways. EG20 with ZA preload 267 N/um, HIWIN, and 0.7 for its seat
    pub const RAIL15: (f64, f64) = (130e6, 130e6); // EG15 with ZA preload 186 N/um, the same way
    pub const NUT16: f64 = 120e6; // ball nut 1610
    pub const NUT12: f64 = 80e6;
    pub const PAIR: f64 = 60e6; // two small angular contact bearings, along
    pub const FRONT: f64 = 80e6; // each of the two front bearings of the spindle, across
    pub const REAR: f64 = 50e6;
    pub const CONE: f64 = 8e4; // Nm for one radian: cone ISO 20 in the spindle
    pub const JOINT: (f64, f64) = (2e9, 5e6); // pressed on epoxy: along, and Nm/rad
}

pub struct Cutter {
    pub id: String,
    pub dia: f64,
    pub shank: f64,
    pub reach: f64,
    pub flutes: f64,
    pub out: f64,
    pub edge: f64,  // length of the flutes, above them a thick neck
    pub lead: f64,  // angle of the edge to the ground, degrees
    pub feed: bool, // high-feed cutter: only for roughing
}

impl Cutter {
    pub fn read(r: &Row) -> Cutter {
        let f = |n: &str| r.f(n);
        Cutter {
            id: r["id"].into(),
            dia: f("dia"),
            shank: f("shank"),
            reach: f("reach"),
            flutes: f("flutes"),
            out: f("out"),
            edge: f("edge"),
            lead: f("lead"),
            feed: &r["kind"] == "feed",
        }
    }
}

/// Where the machine stands, in mm of the hall.
#[derive(Clone, Copy, Debug)]
pub struct Stand {
    pub x: f64,    // of the spindle
    pub nose: f64, // height of the spindle nose
    pub y: f64,    // middle of the table
}

pub struct Frame {
    pub grid: Grid,
    pub tip: (usize, P3),
    pub nose: (usize, P3),
    pub work: (usize, P3),
}

pub const HOLDER: f64 = 30.0; // mm, nose to nut

pub fn along(ea: f64, long: f64, more: &[f64]) -> f64 {
    1.0 / (long / ea + more.iter().map(|k| 1.0 / k).sum::<f64>())
}

/// Everything from the carriage on the beam down to the tip of the cutter. The mill cell and the long mill share it.
pub struct Head {
    high: Vec<f64>,
    car: Vec<usize>,
    slide: Vec<usize>,
    house: Vec<usize>,
    shaft: Vec<usize>,
    cone: usize,
    nut: usize,
    neck: usize,
    root: usize,
    tip: usize,
    end: P3,
    /// Where the head is drawn: shift from the numbers of the mill cell
    y: f64,
    z: f64,
}

fn metres(v: P3) -> P3 {
    v.map(|x| x / 1000.0)
}

fn wide(c: &Cell, n: &str, i: usize) -> f64 {
    let b = c.bounds(n);
    (b.1[i] - b.0[i]) / 1000.0
}

/// Middle of a part of the slide or carriage, moved with it.
fn shifted(c: &Cell, n: &str, s: Stand, with_z: bool, y: f64) -> P3 {
    let (dx, dn) = (s.x - c.middle("Z slide")[0], s.nose - c.bounds("Spindle").0[2]);
    let p = c.middle(n);
    [p[0] + dx, p[1] + y, p[2] + if with_z { dn } else { 0.0 }]
}

impl Head {
    /// `along`: how far the whole head stands from where it is drawn, along the bed.
    pub fn nodes(c: &Cell, s: Stand, t: &Cutter, along: f64, node: &mut impl FnMut(P3) -> usize) -> Head {
        let mid = |n: &str| c.middle(n);
        let of_z = |n: &str| shifted(c, n, s, true, along);
        // the mill cell is drawn with its spindle at y 2392 and the lower end of its carriage at z 420
        let (y, z) = (mid("Spindle nut")[1] - 2392.0 + along, c.bounds("X carriage").0[2] - 420.0);
        let spindle_y = 2392.0 + y;
        // carriage, from the top to its lower end
        let plate = c.bounds("X carriage");
        let cy = (plate.0[1] + plate.1[1]) / 2.0 + along;
        let (z1, z2) = (of_z("Z block")[2], of_z("Z block 2")[2]);
        let drive = mid("X nut housing");
        let mut high = vec![z1, z2, mid("X block")[2], mid("X block 3")[2], drive[2], 790.0 + z];
        high.sort_by(f64::total_cmp);
        high.dedup_by(|b, a| *b - *a < 4.0);
        let car: Vec<usize> = high.iter().map(|z| node([s.x, cy, *z])).collect();
        // slide, spindle, shaft, holder, cutter
        let slide_y = mid("Z slide")[1] + along;
        let clamp = [of_z("Spindle clamp")[2], of_z("Spindle clamp 2")[2]];
        let slide: Vec<usize> = [clamp[0], z1, z2, clamp[1]].iter().map(|z| node([s.x, slide_y, *z])).collect();
        let house: Vec<usize> =
            [s.nose + 24.0, clamp[0], s.nose + 180.0, clamp[1]].iter().map(|z| node([s.x, spindle_y, *z])).collect();
        let axis = |z: f64| [s.x, spindle_y, z];
        let shaft: Vec<usize> = [s.nose + 180.0, s.nose + 24.0, s.nose].iter().map(|z| node(axis(*z))).collect();
        let cone = node(axis(s.nose));
        let nut = node(axis(s.nose - HOLDER));
        let neck = node(axis(s.nose - HOLDER - (t.out - t.reach).max(1.0)));
        let root = node(axis(s.nose - HOLDER - t.out + t.edge.min(t.reach - 1.0)));
        let end = axis(s.nose - HOLDER - t.out);
        let tip = node(end);
        Head { high, car, slide, house, shaft, cone, nut, neck, root, tip, end, y, z }
    }

    fn near(&self, z: f64) -> usize {
        let h = &self.high;
        self.car[(0..h.len()).min_by(|a, b| (h[*a] - z).abs().total_cmp(&(h[*b] - z).abs())).unwrap()]
    }

    /// Joins the head to the node of the beam behind it. leg: x of the left leg, beside which the X screw is held.
    #[allow(clippy::too_many_arguments)]
    pub fn join(&self, g: &mut Grid, c: &Cell, s: Stand, t: &Cutter, q: f64, beam: usize, leg: f64, along_y: f64) {
        let m = metres;
        let k6 = |x: f64, y: f64, z: f64| [x * q, y * q, z * q, 0.0, 0.0, 0.0];
        let of_x = |n: &str| shifted(c, n, s, false, along_y);
        let of_z = |n: &str| shifted(c, n, s, true, along_y);
        let wide = |n: &str, i: usize| wide(c, n, i);
        let (car, slide, house, shaft, high) = (&self.car, &self.slide, &self.house, &self.shaft, &self.high);
        let uy = [0.0, 1.0, 0.0];
        let (z1, z2) = (of_z("Z block")[2], of_z("Z block 2")[2]);
        let drive = of_x("X nut housing");
        let top = 790.0 + self.z;
        // carriage on the beam
        g.tag = "X blocks";
        for n in ["X block", "X block 2", "X block 3", "X block 4"] {
            let p = of_x(n);
            g.spring(Some(beam), self.near(p[2]), m(p), k6(0.0, spring::RAIL20.0, spring::RAIL20.1));
        }
        let core = STEEL.0 * PI / 4.0 * 0.0135f64.powi(2);
        g.tag = "X screw";
        let screw = along(core, (s.x - leg + 40.0) / 1000.0, &[spring::NUT16, spring::PAIR]);
        g.spring(Some(beam), self.near(drive[2]), m([s.x, drive[1], drive[2]]), k6(screw, 0.0, 0.0));
        let part = Section::bar(STEEL, wide("X carriage", 0), wide("X carriage", 1));
        (0..high.len() - 1).for_each(|i| g.beam(car[i], car[i + 1], &part, uy));
        g.mass(self.near(top), m([s.x, 2550.0 + self.y, 800.0 + self.z]), 2.0, [0.1, 0.1, 0.1]);
        // slide on the carriage
        g.tag = "Z blocks";
        for n in ["Z block", "Z block 2", "Z block 3", "Z block 4"] {
            let p = of_z(n);
            let up = (p[2] - z2).abs() < 1.0;
            g.spring(
                Some(self.near(if up { z2 } else { z1 })),
                slide[if up { 2 } else { 1 }],
                m(p),
                k6(spring::RAIL15.1, spring::RAIL15.0, 0.0),
            ); // fmt: skip
        }
        let core = STEEL.0 * PI / 4.0 * 0.0095f64.powi(2);
        g.tag = "Z screw";
        let hang = (780.0 + self.z - of_z("Z nut")[2]).max(20.0) / 1000.0;
        let screw = along(core, hang, &[spring::NUT12, spring::PAIR]);
        g.spring(Some(self.near(top)), slide[2], m(of_z("Z nut")), k6(0.0, 0.0, screw));
        g.tag = "slide";
        let flat = Section::bar(ALUMINIUM, wide("Z slide", 0), wide("Z slide", 1));
        (0..3).for_each(|i| g.beam(slide[i], slide[i + 1], &flat, uy));
        g.tag = "spindle housing";
        let round = Section::round(STEEL, 0.08, 0.06);
        (0..3).for_each(|i| g.beam(house[i], house[i + 1], &round, uy));
        g.rigid(slide[0], house[1]);
        g.rigid(slide[3], house[3]);
        let axis = |z: f64| [s.x, 2392.0 + self.y, z];
        g.mass(house[2], m(axis(s.nose + 150.0)), 2.3, [0.06, 0.06, 0.2]);
        g.tag = "spindle shaft";
        let spin = Section::round(STEEL, 0.032, 0.01);
        g.beam(shaft[0], shaft[1], &spin, uy);
        g.beam(shaft[1], shaft[2], &spin, uy);
        g.tag = "spindle bearings";
        for z in [14.0, 34.0] {
            g.spring(Some(house[0]), shaft[1], m(axis(s.nose + z)), k6(spring::FRONT, spring::FRONT, spring::PAIR));
        }
        g.spring(Some(house[2]), shaft[0], g.at[shaft[0]], [spring::REAR * q, spring::REAR * q, 1e6, 0.0, 0.0, 1e3]);
        g.tag = "cone";
        let stiff = [4e8 * q, 4e8 * q, 4e8 * q, spring::CONE * q, spring::CONE * q, 1e5];
        g.spring(Some(shaft[2]), self.cone, g.at[self.cone], stiff);
        g.tag = "cutter and holder";
        g.beam(self.cone, self.nut, &Section::round(STEEL, 0.028, 0.0), uy);
        g.beam(self.nut, self.neck, &Section::round(CARBIDE, t.shank * 0.97 / 1000.0, 0.0), uy);
        g.beam(self.neck, self.root, &Section::round(CARBIDE, t.dia * 0.95 / 1000.0, 0.0), uy);
        g.beam(self.root, self.tip, &Section::round(CARBIDE, t.dia * 0.8 / 1000.0, 0.0), uy);
    }

    pub fn frame(&self, grid: Grid, work: usize) -> Frame {
        let end = metres(self.end);
        Frame { grid, tip: (self.tip, end), nose: (self.shaft[2], end), work: (work, end) }
    }
}

/// A mill as the checks see it: its folder, its frame with one cutter over one place, and the places that are looked at.
#[derive(Clone, Copy)]
pub struct Machine {
    pub folder: &'static str,
    pub area: &'static str,
    pub frame: fn(&Cell, Stand, &Cutter, &Guess) -> Frame,
    pub stands: fn(&Cutter) -> Vec<Stand>,
    pub least: f64, // N/um, softest spindle that is allowed
}

pub const SMALL: Machine = Machine { folder: "Mill", area: "chatter", frame, stands, least: 2.0 };

/// The whole mill cell with one cutter over one place of the pallet.
pub fn frame(c: &Cell, s: Stand, t: &Cutter, guess: &Guess) -> Frame {
    let m = metres;
    let q = guess.soft;
    let k6 = |x: f64, y: f64, z: f64| [x * q, y * q, z * q, 0.0, 0.0, 0.0];
    let mid = |n: &str| c.middle(n);
    let wide = |n: &str, i: usize| wide(c, n, i);
    let xp = mid("Table plate")[0];
    let dy = s.y - mid("Table plate")[1];
    let of_t = |n: &str| [mid(n)[0], mid(n)[1] + dy, mid(n)[2]];
    let mut at: Vec<P3> = vec![];
    let mut node = |p: P3| {
        at.push(m(p));
        at.len() - 1
    };
    // bed, legs, beam
    let (ll, lr) = (mid("Leg left"), mid("Leg right"));
    let beam = mid("Beam");
    let beam_low = c.bounds("Beam").0[2];
    let bed: Vec<usize> = [2640.0, 2420.0, 2180.0].iter().map(|y| node([xp, *y, 90.0])).collect();
    let foot: Vec<usize> = [ll, lr].iter().map(|l| node([l[0], l[1], 150.0])).collect();
    let head: Vec<usize> = [ll, lr].iter().map(|l| node([l[0], l[1], beam_low])).collect();
    let span: Vec<usize> = [ll[0], s.x, lr[0]].iter().map(|x| node([*x, beam[1], beam[2]])).collect();
    let own = Head::nodes(c, s, t, 0.0, &mut node);
    // table and pallet
    let ty = s.y;
    let pz = mid("Table plate")[2];
    let ends = [xp - 243.0, xp - 218.0, xp - 205.0, xp, xp + 205.0, xp + 218.0, xp + 243.0];
    let table: Vec<usize> = ends.iter().map(|x| node([*x, ty, pz])).collect();
    let mid_pallet = 295.5;
    let mut px = vec![xp - 243.0, xp - 218.0, xp, xp + 218.0, xp + 243.0];
    if !px.iter().any(|x| (x - s.x).abs() < 1.0) {
        px.push(s.x);
        px.sort_by(f64::total_cmp);
    }
    let pallet: Vec<usize> = px.iter().map(|x| node([*x, ty, mid_pallet])).collect();

    let mut g = Grid::new(at);
    let (ux, uz) = ([1.0, 0.0, 0.0], [0.0, 0.0, 1.0]);
    let bedding = Section::bar(MINERAL, wide("Bed", 0), wide("Bed", 2) * 0.93); // less for the channel
    g.tag = "bed";
    g.beam(bed[0], bed[1], &bedding, uz);
    g.beam(bed[1], bed[2], &bedding, uz);
    g.tag = "feet";
    for (x, y, n) in [(ll[0], 2650.0, 0), (lr[0], 2650.0, 0), (ll[0], 2180.0, 2), (lr[0], 2180.0, 2)] {
        g.spring(None, bed[n], m([x, y, 0.0]), k6(30e6, 30e6, 100e6));
    }
    g.tag = "legs";
    let leg = Section::tube(STEEL, 0.12, 0.08, 0.008).with(Section::bar(MINERAL, 0.104, 0.064));
    let joint = pressed(q);
    for (i, (low, high)) in foot.into_iter().zip(head).enumerate() {
        g.spring(Some(bed[0]), low, g.at[low], joint);
        g.beam(low, high, &leg, ux);
        g.spring(Some(high), span[2 * i], g.at[high], joint);
    }
    g.tag = "beam";
    let tube = beam_tube(c);
    g.beam(span[0], span[1], &tube, uz);
    g.beam(span[1], span[2], &tube, uz);
    own.join(&mut g, c, s, t, q, span[1], ll[0], 0.0);
    // table on the bed
    g.tag = "Y blocks";
    let bed_mid = bed[1];
    for (i, n) in ["Y block", "Y block 2", "Y block 3", "Y block 4"].iter().enumerate() {
        g.spring(
            Some(bed_mid),
            table[if i < 2 { 2 } else { 4 }],
            m(of_t(n)),
            k6(spring::RAIL20.1, 0.0, spring::RAIL20.0),
        );
    }
    let core = STEEL.0 * PI / 4.0 * 0.0135f64.powi(2);
    g.tag = "Y screw";
    let screw = along(core, (of_t("Y nut")[1] - 2280.0) / 1000.0, &[spring::NUT16, spring::PAIR]);
    g.spring(Some(bed_mid), table[3], m(of_t("Y nut")), k6(0.0, screw, 0.0));
    g.tag = "table plate";
    let top = Section::bar(ALUMINIUM, wide("Table plate", 1), wide("Table plate", 2));
    (0..6).for_each(|i| g.beam(table[i], table[i + 1], &top, uz));
    g.tag = "pallet";
    let board = Section::bar(ALUMINIUM, 0.24, 0.025);
    (0..pallet.len() - 1).for_each(|i| g.beam(pallet[i], pallet[i + 1], &board, uz));
    g.tag = "lips and cams";
    // the lips pull down at the ends, the cams push up beside them. Both hold while they are pressed together
    for (e, x) in [(0usize, px[0]), (px.len() - 1, px[px.len() - 1])] {
        let near_t = if e == 0 { 0 } else { 6 };
        g.spring(Some(table[near_t]), pallet[e], m([x, ty, 300.0]), k6(75e6, 50e6, 150e6));
        let (a, b) = if e == 0 { (1, 1) } else { (px.len() - 2, 5) };
        for y in [-82.0, 78.0] {
            g.spring(Some(table[b]), pallet[a], m([px[a], ty + y, 283.0]), k6(5e6, 5e6, 60e6));
        }
        g.mass(table[near_t], m([x, ty, 240.0]), 4.0, [0.03, 0.2, 0.1]);
    }
    let over = pallet[px.iter().position(|x| (x - s.x).abs() < 1.0).unwrap()];
    g.mass(over, m([s.x, ty, 340.0]), 5.0, [0.3, 0.2, 0.06]);
    own.frame(g, over)
}

/// Two faces pressed together on a layer of epoxy.
pub fn pressed(q: f64) -> [f64; 6] {
    let (push, turn) = spring::JOINT;
    [push * q, push * q, push * q, turn * q, turn * q, turn * q]
}

/// The filled tube that carries the head.
pub fn beam_tube(c: &Cell) -> Section {
    let high = wide(c, "Beam", 2);
    Section::tube(STEEL, 0.16, high, 0.008).with(Section::bar(MINERAL, 0.144, high - 0.016))
}

impl Frame {
    /// What gives way when the cut pushes along x, y or z, largest share first.
    pub fn weak(&self, way: usize) -> Vec<(&'static str, f64)> {
        let mut f = vec![0.0; self.grid.size()];
        self.grid.load(self.nose.0, self.nose.1, way, 1.0, &mut f);
        self.grid.load(self.work.0, self.work.1, way, -1.0, &mut f);
        self.grid.shares(&self.grid.solve(&f))
    }

    /// How far cutter and blank move apart under 1 N, m: along x, y and z. nose: with a cutter and holder that cannot bend.
    pub fn gives(&self, nose: bool) -> P3 {
        let a = if nose { self.nose } else { self.tip };
        let b = self.work;
        std::array::from_fn(|w| {
            let mut f = vec![0.0; self.grid.size()];
            self.grid.load(a.0, a.1, w, 1.0, &mut f);
            self.grid.load(b.0, b.1, w, -1.0, &mut f);
            let u = self.grid.solve(&f);
            self.grid.moves(a.0, a.1, &u)[w] - self.grid.moves(b.0, b.1, &u)[w]
        })
    }

    /// Vibrations as they show between cutter and blank: circular frequency, x, y and z for a modal mass of one.
    pub fn swings(&self) -> Vec<[f64; 4]> {
        (self.grid.modes().iter())
            .filter(|m| m.0 < 2.0 * PI * 20_000.0)
            .map(|(w, s)| {
                let (a, b) = (self.grid.moves(self.tip.0, self.tip.1, s), self.grid.moves(self.work.0, self.work.1, s));
                [*w, a[0] - b[0], a[1] - b[1], a[2] - b[2]]
            })
            .collect()
    }
}

type Z = (f64, f64); // complex number

fn mul(a: Z, b: Z) -> Z {
    (a.0 * b.0 - a.1 * b.1, a.0 * b.1 + a.1 * b.0)
}

fn add(a: Z, b: Z) -> Z {
    (a.0 + b.0, a.1 + b.1)
}

fn times(k: f64, a: Z) -> Z {
    (k * a.0, k * a.1)
}

type M = [[Z; 3]; 3];

fn det(m: &M) -> Z {
    let two = |a: Z, b: Z, c: Z, d: Z| add(mul(a, d), times(-1.0, mul(b, c)));
    let p = mul(m[0][0], two(m[1][1], m[1][2], m[2][1], m[2][2]));
    let q = mul(m[0][1], two(m[1][0], m[1][2], m[2][0], m[2][2]));
    let r = mul(m[0][2], two(m[1][0], m[1][1], m[2][0], m[2][1]));
    add(add(p, times(-1.0, q)), r)
}

/// The cut: teeth, tangential pressure in N/m2, radial over tangential force, the angles where a tooth enters and leaves,
/// diameter in m, and the damping of the flank in N/m: force = rub x depth / cutting speed x speed towards the metal.
#[derive(Clone, Copy, Debug)]
pub struct Cut {
    pub teeth: f64,
    pub press: f64,
    pub radial: f64,
    pub from: f64,
    pub to: f64,
    pub dia: f64,
    pub rub: f64,
    pub lead: f64, // angle between edge and ground: a quarter turn for an end mill
}

impl Cut {
    /// For a tooth at an angle: the way into the metal, and the force on the cutter for one newton along the cut.
    fn tooth(&self, p: f64) -> (P3, P3) {
        let (s, c) = p.sin_cos();
        let (sl, cl) = self.lead.sin_cos();
        let n = [s * sl, c * sl, -cl];
        (n, [-c - self.radial * n[0], s - self.radial * n[1], -self.radial * n[2]])
    }

    /// Mean over a turn, for one metre of depth: change of the force with the chip, and damping by the flank for 1 m/s of cutting speed.
    fn mean(&self) -> ([[f64; 3]; 3], [[f64; 3]; 3]) {
        let (mut b, mut r) = ([[0.0; 3]; 3], [[0.0; 3]; 3]);
        let parts = 180;
        let step = (self.to - self.from) / parts as f64;
        let k = self.teeth / (2.0 * PI) * step / self.lead.sin();
        for i in 0..parts {
            let (n, f) = self.tooth(self.from + step * (i as f64 + 0.5));
            for (x, y) in (0..9).map(|q| (q / 3, q % 3)) {
                b[x][y] += k * self.press * f[x] * n[y];
                r[x][y] += k * self.rub * n[x] * n[y];
            }
        }
        (b, r)
    }
}

/// How the machine answers between cutter and blank at each frequency.
pub struct Answer {
    points: Vec<(f64, M, f64)>, // w, answer, its size
}

impl Answer {
    pub fn new(swings: &[[f64; 4]], damping: f64) -> Answer {
        let mut points = vec![];
        let mut hz: f64 = 2.0;
        while hz < 16_000.0 {
            let w = 2.0 * PI * hz;
            let mut g: M = [[(0.0, 0.0); 3]; 3];
            for m in swings {
                let (re, im) = (m[0] * m[0] - w * w, 2.0 * damping * m[0] * w);
                let q = re * re + im * im;
                for (i, j) in (0..9).map(|q| (q / 3, q % 3)) {
                    let p = m[1 + i] * m[1 + j] / q;
                    g[i][j].0 += p * re;
                    g[i][j].1 -= p * im;
                }
            }
            points.push((w, g, g.iter().flatten().map(|v| v.0 * v.0 + v.1 * v.1).sum::<f64>().sqrt()));
            hz += (hz * 0.004).min(12.0);
        }
        Answer { points }
    }

    /// Does the cut calm down after a push? True if the curve of Nyquist does not go round zero.
    pub fn calm(&self, cut: &Cut, rpm: f64, deep: f64) -> bool {
        let (b, r) = cut.mean();
        let speed = PI * cut.dia * rpm / 60.0;
        let tooth = 60.0 / rpm / cut.teeth;
        let (mut turn, mut last) = (0.0, None::<f64>);
        let size = |m: &[[f64; 3]; 3]| m.iter().flatten().map(|v| v * v).sum::<f64>().sqrt();
        let (push, rub) = (2.0 * deep * size(&b), deep / speed * size(&r));
        // Where the loop is weaker than a quarter, det stays right of zero and the curve cannot go round it. Of such a
        // stretch only the first and the last point count.
        let weak: Vec<bool> = self.points.iter().map(|(w, _, g)| (push + w * rub) * g < 0.25).collect();
        for (at, (w, g, _)) in self.points.iter().enumerate() {
            if weak[at] && at > 0 && weak[at - 1] && weak.get(at + 1) == Some(&true) {
                continue;
            }
            // det(1 + jwRG - (1 - e^-jwT) BG): the first two terms are the machine with its rubbing flank
            let (s, c) = (w * tooth).sin_cos();
            let own: M = std::array::from_fn(|i| {
                std::array::from_fn(|k| (-deep * b[i][k] * (1.0 - c), -deep * b[i][k] * s + w * deep / speed * r[i][k]))
            });
            let m: M = std::array::from_fn(|i| {
                std::array::from_fn(|j| {
                    let v = (0..3).fold((0.0, 0.0), |a, k| add(a, mul(own[i][k], g[k][j])));
                    (v.0 + (i == j) as u8 as f64, v.1)
                })
            });
            let d = det(&m);
            let angle = d.1.atan2(d.0);
            if let Some(l) = last {
                let mut step = angle - l;
                step -= (step / (2.0 * PI)).round() * 2.0 * PI;
                turn += step;
            }
            last = Some(angle);
        }
        turn.abs() < PI
    }

    /// Largest depth in m up to which every smaller one is calm, at most `most`.
    pub fn deepest(&self, cut: &Cut, rpm: f64, most: f64) -> f64 {
        let mut low = 0.0;
        let mut deep = 5e-6f64.min(most);
        while self.calm(cut, rpm, deep) {
            low = deep;
            if deep >= most {
                return most;
            }
            deep = (deep * 1.35).min(most);
        }
        let mut high = deep;
        for _ in 0..8 {
            let mid = (low + high) / 2.0;
            if self.calm(cut, rpm, mid) { low = mid } else { high = mid }
        }
        low
    }
}

/// Runs the cut in time, tooth by tooth. Gives the swing between one tooth and the next that is left in the last third of
/// the run, as a share of the feed of a tooth. It fades in a calm cut and grows in a wild one.
pub fn play(swings: &[[f64; 4]], damping: f64, cut: &Cut, rpm: f64, deep: f64, teeth: usize) -> f64 {
    let tooth = 60.0 / rpm / cut.teeth;
    let own: Vec<&[f64; 4]> = swings.iter().filter(|s| s[0] < 2.0 * PI * 12_000.0).collect();
    let edge = deep / cut.lead.sin();
    // short steps: for the fastest swing, and for a flank that brakes a light cutter hard
    let brake = cut.rub * edge / (PI * cut.dia * rpm / 60.0) * cut.teeth;
    let rate: f64 = own.iter().map(|m| (m[1] * m[1] + m[2] * m[2] + m[3] * m[3]) * brake).sum();
    let n = ((tooth * (12_000.0 * 14.0f64).max(3.0 * rate)).ceil() as usize).max(120);
    let dt = tooth / n as f64;
    let mut s = vec![(0.0f64, 0.0f64); own.len()];
    let mut past = vec![[0.0f64; 3]; n];
    let feed = 0.05e-3 / cut.lead.sin();
    let mut last = 0.0f64;
    for i in 0..n * teeth {
        let at: P3 = std::array::from_fn(|w| own.iter().zip(&s).map(|(m, q)| m[1 + w] * q.0).sum());
        let v: P3 = std::array::from_fn(|w| own.iter().zip(&s).map(|(m, q)| m[1 + w] * q.1).sum());
        let old = past[i % n];
        let mut f = [0.0; 3];
        for j in 0..cut.teeth as usize {
            let p = (2.0 * PI * ((i as f64 / n as f64 + j as f64) / cut.teeth)).rem_euclid(2.0 * PI);
            if p < cut.from || p > cut.to {
                continue;
            }
            let (into, force) = cut.tooth(p);
            let h = feed * into[0] + (0..3).map(|w| (at[w] - old[w]) * into[w]).sum::<f64>();
            if h > 0.0 {
                let rub = cut.rub * edge / (PI * cut.dia * rpm / 60.0) * (0..3).map(|w| v[w] * into[w]).sum::<f64>();
                (0..3).for_each(|w| f[w] += cut.press * edge * h * force[w] - rub * into[w]);
            }
        }
        let seen = (0..3).map(|w| (at[w] - old[w]).powi(2)).sum::<f64>().sqrt();
        if 3 * i > 2 * n * teeth {
            last = last.max(seen);
        }
        past[i % n] = at;
        for (m, q) in own.iter().zip(s.iter_mut()) {
            let push = (0..3).map(|w| m[1 + w] * f[w]).sum::<f64>() - 2.0 * damping * m[0] * q.1 - m[0] * m[0] * q.0;
            q.1 += push * dt;
            q.0 += q.1 * dt;
        }
    }
    last / feed
}

/// Pressure on the tooth in N/m2 for a mean chip in mm.
pub fn press(metal: &Row, chip: f64) -> f64 {
    metal.f("kc") * metal.f("rake") * chip.powf(-metal.f("mc")) * 1e6
}

/// How much more a tooth presses if its chip gets thicker, N/m2: the slope of the curve, not its value.
fn slope(metal: &Row, chip: f64) -> f64 {
    press(metal, chip) * (1.0 - metal.f("mc"))
}

/// A cut that takes a share of the diameter, with the feed against the teeth (climb). 1: a full slot, the first track of a pocket.
pub fn side(t: &Cutter, metal: &Row, wide: f64) -> Cut {
    Cut { from: PI - (1.0 - 2.0 * wide).acos(), ..slot(t, metal) }
}

/// Full width: the worst that a program of the cell asks for.
pub fn slot(t: &Cutter, metal: &Row) -> Cut {
    let lead = t.lead.to_radians();
    let chip = 0.6 * if t.feed { metal.f("fz_feed") * lead.sin() } else { (metal.f("fz_per_mm") * t.dia).min(0.13) };
    let radial = metal.f("radial");
    Cut {
        teeth: t.flutes,
        press: slope(metal, chip),
        radial,
        from: 0.0,
        to: PI,
        dia: t.dia / 1000.0,
        rub: metal.f("rub"),
        lead,
    }
}

/// Places at which the machine is looked at: middle and both ends of the pallet, low and high.
pub fn stands(t: &Cutter) -> Vec<Stand> {
    let low = (314.0 + HOLDER + t.out).max(361.0);
    let high = (413.0 + HOLDER + t.out - t.reach * 0.2).clamp(low, 537.0);
    vec![
        Stand { x: 5606.0, nose: low, y: 2392.0 },
        Stand { x: 5400.0, nose: high, y: 2290.0 },
        Stand { x: 5820.0, nose: low, y: 2500.0 },
    ]
}

/// Speed and depth (mm) for each end mill and metal, with a reserve.
pub struct Safe {
    pub cutter: String,
    pub metal: String,
    pub rpm: f64,
    pub limit: f64,
    pub tip: f64, // N/um, softest place and direction
    /// Limits for narrower cuts at the same speed: share of the diameter, mm
    pub narrow: Vec<(f64, f64)>,
}

pub const RESERVE: f64 = 0.7;

/// Answers of the machine for one cutter: at each place, and with the feed in several directions.
fn answers(k: &Machine, c: &Cell, t: &Cutter, guess: &Guess) -> Vec<Answer> {
    let mut out = vec![];
    for s in (k.stands)(t) {
        let w = (k.frame)(c, s, t, guess).swings();
        for (s, c) in [(0.0, 1.0), (1.0, 0.0), (FRAC_1_SQRT_2, FRAC_1_SQRT_2), (FRAC_1_SQRT_2, -FRAC_1_SQRT_2)] {
            let turned: Vec<[f64; 4]> =
                w.iter().map(|m| [m[0], m[1] * c + m[2] * s, m[2] * c - m[1] * s, m[3]]).collect();
            out.push(Answer::new(&turned, guess.damping));
        }
    }
    out
}

/// The rubbing flank may make a cut this many times deeper, no more. The curve of Nyquist sees the mean of a turn. For slim
/// cutters it promises 40 times, but `play` runs wild beyond 13 times.
const TRUST: f64 = 8.0;

/// Smallest of the limits at all places, directions and near this speed, mm.
fn robust(all: &[Answer], cut: &Cut, rpm: f64, most: f64) -> f64 {
    let mut least = most / 1000.0;
    for f in [0.97, 1.0, 1.03] {
        for a in all {
            let bare = a.deepest(&Cut { rub: 0.0, ..*cut }, rpm * f, least);
            least = a.deepest(cut, rpm * f, least.min(TRUST * bare));
        }
    }
    least * 1000.0
}

/// Feed in mm/s at a speed, as in design/Mill/src/work.py.
pub fn feed(t: &Cutter, metal: &Row, rpm: f64) -> f64 {
    let tooth = if t.feed { metal.f("fz_feed") } else { (metal.f("fz_per_mm") * t.dia).min(0.13) };
    (rpm / 60.0 * t.flutes * tooth).min(133.0)
}

/// The generator of the programs goes no deeper than this in one pass, mm.
pub fn ceiling(t: &Cutter, metal: &Row) -> f64 {
    if t.feed {
        return 0.5; // the flat part of its edge ends there
    }
    let long = t.reach / t.dia;
    let k = if long <= 3.7 {
        [0.6, 0.25]
    } else if long <= 5.6 {
        [0.45, 0.18]
    } else {
        [0.3, 0.1]
    };
    t.dia * k[(&metal["metal"] == "steel") as usize]
}

pub fn mills(d: &Design) -> Vec<Cutter> {
    mills_of(d, "Mill")
}

/// Cutters of a mill: those of the mill cell, and what another mill has besides them.
pub fn mills_of(d: &Design, folder: &str) -> Vec<Cutter> {
    let mut rows = vec![d.rows("Mill/inputs/cutters.csv")];
    if folder != "Mill" {
        rows.push(d.rows(&format!("{folder}/inputs/cutters.csv")));
    }
    let all = rows.iter().flat_map(|t| t.iter());
    all.filter(|r| ["mill", "feed"].contains(&&r["kind"])).map(Cutter::read).collect()
}

/// Looks for the speed at which each end mill removes most without chatter.
pub fn safe(k: &Machine, c: &Cell, d: &Design) -> Vec<Safe> {
    let metals = d.rows("Mill/inputs/metals.csv");
    let jobs: Vec<(Cutter, &Row)> = mills_of(d, k.folder)
        .into_iter()
        .flat_map(|t| metals.iter().map(move |m| (Cutter { id: t.id.clone(), ..t }, m)))
        .collect();
    std::thread::scope(|s| {
        let run: Vec<_> = (jobs.iter())
            .map(|(t, m)| {
                s.spawn(move || {
                    let (usual, unlucky) = (answers(k, c, t, &USUAL), answers(k, c, t, &UNLUCKY));
                    // what the programs use must also be calm on a bad day
                    let sure = |cut: &Cut, n: f64, most: f64| {
                        let bad = robust(&unlucky, cut, n, RESERVE * most) / RESERVE;
                        0.97 * robust(&usual, cut, n, bad) // the search for the limit is good to 3 %
                    };
                    let most = (m.f("vc_mill") * 1000.0 / PI / t.dia).min(24_000.0);
                    let speeds = (0..=20).map(|i| most * (0.4 + 0.6 * i as f64 / 20.0)).filter(|n| *n >= 3000.0);
                    let top = ceiling(t, m);
                    let best = speeds
                        .map(|n| (n, sure(&slot(t, m), n, if t.feed { top / RESERVE } else { 2.0 * top })))
                        .max_by(|a, b| (feed(t, m, a.0) * a.1).total_cmp(&(feed(t, m, b.0) * b.1)));
                    let (rpm, limit) = best.expect("a speed");
                    let soft = |s: Stand| {
                        let g = (k.frame)(c, s, t, &USUAL).gives(false);
                        1e-6 / g[0].max(g[1])
                    };
                    let tip = (k.stands)(t).into_iter().map(soft).fold(f64::INFINITY, f64::min);
                    let at = |w: &f64| {
                        (*w, sure(&side(t, m, *w), rpm, if t.feed { top / RESERVE } else { (4.0 * top).min(t.edge) }))
                    };
                    let narrow = [0.03, 0.1, 0.2, 0.35, 0.6, 0.8].iter().map(at).collect();
                    Safe { cutter: t.id.clone(), metal: m["metal"].into(), rpm, limit, tip, narrow }
                })
            })
            .collect();
        run.into_iter().map(|r| r.join().unwrap()).collect()
    })
}

pub fn run(d: &Design) -> Vec<Finding> {
    judge(d, &SMALL)
}

/// Is what the programs take from data/depths.csv still true, and does it hold on a bad day?
pub fn judge(d: &Design, k: &Machine) -> Vec<Finding> {
    let c = &Cell::of(d, k.folder);
    let id = |what: &str| format!("{}.{what}", k.area);
    let metals = &d.rows("Mill/inputs/metals.csv");
    let table = &d.rows(&format!("{}/data/depths.csv", k.folder));
    let tools = mills_of(d, k.folder);
    let (want_depths, want_bad, want_wave) = (d.wants(&id("depths")), d.wants(&id("bad_day")), d.wants(&id("in_time")));
    // for each cutter: depth of the table over the limit, the same on a bad day, what is left of a push, softest spindle
    type Seen = (Vec<(f64, String)>, Vec<(f64, String)>, Vec<(f64, String)>, Vec<(f64, String)>);
    let seen: Vec<Seen> = std::thread::scope(|s| {
        let run: Vec<_> = (tools.iter())
            .map(|t| {
                s.spawn(move || {
                    let (mut old, mut bad, mut wave, mut soft) = (vec![], vec![], vec![], vec![]);
                    let look = |on: bool, g: &Guess| if on { answers(k, c, t, g) } else { vec![] };
                    let (usual, unlucky) = (look(want_depths, &USUAL), look(want_bad, &UNLUCKY));
                    for m in metals.iter() {
                        let Some(r) = table.iter().find(|r| r["cutter"] == *t.id && r["metal"] == m["metal"]) else {
                            old.push((f64::INFINITY, format!("{} is not in the table", t.id)));
                            continue;
                        };
                        let rpm = r.f("rpm");
                        for (w, name) in [(1.0, "d100"), (0.35, "d35"), (0.03, "d3")] {
                            let used = r.f(name);
                            let at = format!(
                                "{} in {}, {:.0} % wide, {used:.2} mm at {rpm:.0} rpm",
                                t.id,
                                &m["metal"],
                                100.0 * w
                            );
                            let cut = side(t, m, w);
                            old.push((used / robust(&usual, &cut, rpm, 1.2 * used).max(1e-9), at.clone()));
                            let depth = RESERVE * used;
                            bad.push((robust(&unlucky, &cut, rpm, 2.0 * depth) / depth, at));
                        }
                    }
                    for (i, s) in (k.stands)(t).into_iter().enumerate() {
                        let f = (k.frame)(c, s, t, &USUAL);
                        let g = f.gives(true);
                        soft.push((1e-6 / g[0].max(g[1]), format!("{} at x {:.0}, nose {:.0}", t.id, s.x, s.nose)));
                        // the same cut in time, slot in both metals
                        for m in metals.iter() {
                            let Some(r) = table.iter().find(|r| r["cutter"] == *t.id && r["metal"] == m["metal"])
                            else {
                                continue;
                            };
                            if i > 0 || !want_wave {
                                continue;
                            }
                            let w = f.swings();
                            for (wide, name) in [(1.0, "d100"), (0.35, "d35")] {
                                let depth = RESERVE * r.f(name) / 1000.0;
                                let left = play(&w, USUAL.damping, &side(t, m, wide), r.f("rpm"), depth, 160);
                                let at = format!(
                                    "{} in {}, {:.0} % wide, {:.2} mm deep",
                                    t.id,
                                    &m["metal"],
                                    100.0 * wide,
                                    1000.0 * depth
                                );
                                wave.push((left, at));
                            }
                        }
                    }
                    (old, bad, wave, soft)
                })
            })
            .collect();
        run.into_iter().map(|r| r.join().unwrap()).collect()
    });
    let (mut old, mut bad, mut wave, mut soft) = (Worst::most(), Worst::least(), Worst::most(), Worst::least());
    for (a, b, w, s) in seen {
        a.into_iter().for_each(|(v, at)| old.see(v, at));
        b.into_iter().for_each(|(v, at)| bad.see(v, at));
        w.into_iter().for_each(|(v, at)| wave.see(v, at));
        s.into_iter().for_each(|(v, at)| soft.see(v, at));
    }
    let frame = "beams and springs from data/parts.csv, rail blocks from the table of HIWIN for EG blocks with 0.7 for their seats";
    let mut out = vec![
        most(
            &id("depths"),
            "Depth in the table of the programs over the depth at which chatter begins",
            old.value(),
            "x",
            1.03,
        )
        .worst(old.at)
        .basis(format!("{frame}. Damping by the flank: Tyler and others, doi 10.1016/j.precisioneng.2016.03.018"))
        .note("The programs use 0.7 of the table. If the machine changes: verify mill stiff writes the table again"),
        least(
            &id("bad_day"),
            "Depth at which chatter begins over the depth in use, softer machine with less damping",
            bad.value(),
            "x",
            1.0,
        )
        .worst(bad.at)
        .basis("springs 15 % softer, damping 2.0 instead of 2.5 % of critical")
        .note("Damping, spindle bearings and cone are guesses. Trial P17 measures them with a hammer"),
        most(
            &id("in_time"),
            "Swing that is left after 160 teeth, as a share of the feed of one tooth",
            wave.value(),
            "x",
            0.05,
        )
        .worst(wave.at)
        .basis("the cut played tooth by tooth in time, with the first push of the entry"),
        least(
            &id("stiffness"),
            "Softest place between spindle and blank, across the spindle",
            soft.value(),
            "N/µm",
            k.least,
        )
        .worst(soft.at)
        .basis(frame)
        .note("A used mill of 5 t has 20 to 50 (assumption). That is why the cell takes thin layers"),
    ];
    out.retain(|f| d.wants(&f.id));
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Two directions, slot in aluminium.
    fn plain(rub: f64) -> (Vec<[f64; 4]>, Cut) {
        let (k, hz) = (8e6f64, 900.0);
        let w = 2.0 * PI * hz;
        let s = w / k.sqrt(); // modal mass of one
        let cut = Cut { teeth: 3.0, press: 900e6, radial: 0.3, from: 0.0, to: PI, dia: 0.01, rub, lead: PI / 2.0 };
        (vec![[w, s, 0.0, 0.0], [w * 1.2, 0.0, s * 1.2, 0.0], [w * 0.7, 0.0, 0.0, s * 0.6]], cut)
    }

    #[test]
    fn the_curve_of_nyquist_and_the_cut_in_time_agree() {
        let cases = [
            (0.0, 90.0, [9_000.0, 12_000.0, 16_500.0]),
            (1.7e5, 90.0, [6_000.0, 9_000.0, 14_000.0]),
            (1.7e5, 17.0, [6_000.0, 9_000.0, 13_000.0]),
        ]; // fmt: skip
        for (rub, lead, speeds) in cases {
            let (s, cut) = plain(rub);
            let cut = Cut { lead: f64::to_radians(lead), ..cut };
            let a = Answer::new(&s, 0.03);
            for rpm in speeds {
                let deep = a.deepest(&cut, rpm, 0.03);
                assert!(deep > 1e-4 && deep < 0.02, "{deep}");
                let calm = play(&s, 0.03, &cut, rpm, 0.75 * deep, 300);
                let wild = play(&s, 0.03, &cut, rpm, 1.35 * deep, 300);
                assert!(calm < 0.01 && wild > 0.3, "rub {rub}, lead {lead}, {rpm}: {deep} {calm} {wild}");
            }
        }
    }

    #[test]
    fn a_stiffer_machine_cuts_deeper() {
        let (s, cut) = plain(0.0);
        let twice: Vec<[f64; 4]> = s.iter().map(|m| [m[0], m[1] * 0.5f64.sqrt(), m[2] * 0.5f64.sqrt(), m[3]]).collect();
        let deep = |s: &[[f64; 4]]| Answer::new(s, 0.03).deepest(&cut, 11_000.0, 0.05);
        assert!((deep(&twice) / deep(&s) - 2.0).abs() < 0.1);
    }

    /// One direction with full damping of a turning cut: the limit is 2 k z (1 + z) / Ks, whatever the speed, at the least.
    #[test]
    fn the_lowest_limit_is_that_of_tlusty() {
        let (k, hz, z, ks) = (8e6f64, 700.0, 0.03, 1000e6);
        let w = 2.0 * PI * hz;
        // many teeth all round, no radial force: x is pushed by the mean of the tangential force only through its slope
        let s = vec![[w, 0.0, w / k.sqrt(), 0.0]];
        let cut =
            Cut { teeth: 4.0, press: ks, radial: 0.0, from: 0.0, to: PI / 2.0, dia: 0.02, rub: 0.0, lead: PI / 2.0 };
        let a = Answer::new(&s, z);
        let least = (0..400).map(|i| a.deepest(&cut, 2000.0 + 5.0 * i as f64, 0.1)).fold(f64::INFINITY, f64::min);
        // slope of the mean force in y for a move in y: N / 2 pi times the integral of sin cos
        let slope: f64 = ks * 4.0 / (2.0 * PI) * 0.5;
        let want = 2.0 * k * z * (1.0 - z) / slope; // the force pushes away from the metal, so the other side of the circle counts
        assert!((least / want - 1.0).abs() < 0.08, "{least} {want}");
    }
}
