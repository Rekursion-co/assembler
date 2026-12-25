//! Drives machines through their recorded motion and looks for parts that run into each other.
//!
//! Each step is split so that nothing moves more than 8 mm or turns more than 6 degrees between two looks. Groups that turn together
//! are compared in their own frame. Other turned parts get the box round the turned shape, which can only report too much.

use std::collections::{BTreeMap, HashMap, HashSet};

use super::bodies::{Lock, Machine, Part};
use super::motion::{self, Move, P3, Place, Turn};
use crate::scenes::{side_by_side, workers};
use crate::table::{Design, Rows};

/// Overlap in mm that is a contact and not yet a collision.
pub const TOUCH: f64 = 0.3;
const WAY: f64 = 8.0; // mm between two looks
const ANGLE: f64 = 6.0; // degrees between two looks

type Box3 = (P3, P3);

fn three(f: impl FnMut(usize) -> f64) -> P3 {
    std::array::from_fn(f)
}

/// How deep two boxes stand in each other. Less than zero: they are apart.
pub fn overlap(a: &Box3, b: &Box3) -> f64 {
    (0..3).map(|i| a.1[i].min(b.1[i]) - a.0[i].max(b.0[i])).fold(f64::INFINITY, f64::min)
}

fn shifted(b: &Box3, d: P3) -> Box3 {
    (three(|i| b.0[i] + d[i]), three(|i| b.1[i] + d[i]))
}

fn minus(a: P3, b: P3) -> P3 {
    three(|i| a[i] - b[i])
}

pub fn corners(p: &Part) -> Box3 {
    (three(|i| p.centre[i] - p.size[i] / 2.0), three(|i| p.centre[i] + p.size[i] / 2.0))
}

/// A part as boxes. A ring is four boxes round the square that fits into its bore.
fn solid(p: &Part, bore: Option<f64>) -> Vec<Box3> {
    let whole = corners(p);
    if p.shape != "ring" {
        return vec![whole];
    }
    let q = bore.unwrap_or(p.size[0] * 0.6) / 2.0 / 2f64.sqrt();
    let mut out = vec![];
    for i in 0..2 {
        let (mut a, mut b) = (whole, whole);
        a.1[i] = p.centre[i] - q;
        b.0[i] = p.centre[i] + q;
        out.extend([a, b]);
    }
    out
}

fn rotate(v: P3, axis: usize, deg: f64) -> P3 {
    let (s, c) = deg.to_radians().sin_cos();
    let (i, j) = ((axis + 1) % 3, (axis + 2) % 3);
    let mut out = v;
    out[i] = c * v[i] - s * v[j];
    out[j] = s * v[i] + c * v[j];
    out
}

/// Boxes round the turned boxes of a part. A round part that turns on its own axis stays as it is. t.at: in the room.
fn turned(p: &Part, boxes: &[Box3], t: Turn, own_centre: bool) -> Vec<Box3> {
    let along = match p.shape.as_str() {
        "x" => 0,
        "y" => 1,
        "z" | "ring" => 2,
        _ => 9,
    };
    let middle = |i: usize| {
        let lo = boxes.iter().map(|b| b.0[i]).fold(f64::INFINITY, f64::min);
        let hi = boxes.iter().map(|b| b.1[i]).fold(f64::NEG_INFINITY, f64::max);
        (lo + hi) / 2.0
    };
    if along == t.axis && (own_centre || (0..3).filter(|i| *i != t.axis).all(|i| (middle(i) - t.at[i]).abs() < 0.05)) {
        return boxes.to_vec();
    }
    let one = |b: &Box3| {
        let mut out = ([f64::INFINITY; 3], [f64::NEG_INFINITY; 3]);
        for k in 0..8usize {
            let corner = three(|i| if k >> i & 1 == 0 { b.0[i] } else { b.1[i] });
            let r = rotate(minus(corner, t.at), t.axis, t.deg);
            for (i, r) in r.iter().enumerate() {
                out.0[i] = out.0[i].min(r + t.at[i]);
                out.1[i] = out.1[i].max(r + t.at[i]);
            }
        }
        out
    };
    boxes.iter().map(one).collect()
}

struct Group<'a> {
    name: &'a str,
    parts: Vec<(usize, Vec<Box3>)>, // number of the part, its boxes
    round_shoe: bool,
}

/// All boxes of a group, the number of the part for each, and one box round all of them.
#[derive(Clone)]
struct Pack {
    boxes: Vec<Box3>,
    of: Vec<usize>,
    hull: Box3,
}

impl Pack {
    fn new(parts: impl Iterator<Item = (usize, Vec<Box3>)>) -> Pack {
        let (mut boxes, mut of) = (vec![], vec![]);
        for (n, b) in parts {
            of.extend(std::iter::repeat_n(n, b.len()));
            boxes.extend(b);
        }
        let mut hull = ([f64::INFINITY; 3], [f64::NEG_INFINITY; 3]);
        for b in &boxes {
            hull = (three(|i| hull.0[i].min(b.0[i])), three(|i| hull.1[i].max(b.1[i])));
        }
        Pack { boxes, of, hull }
    }
}

type Key = (usize, usize, [u64; 3], i64);

/// One machine on its way through all its jobs.
struct Sweep<'a> {
    m: &'a Machine,
    groups: Vec<Group<'a>>,
    still: Vec<Pack>,
    memo: HashMap<Key, Pack>,
    deep: BTreeMap<(usize, usize), f64>,
    tests: u64,
}

fn bits(v: P3) -> [u64; 3] {
    v.map(|x| (x + 0.0).to_bits())
}

impl<'a> Sweep<'a> {
    fn new(d: &Design, m: &'a Machine, shoes: &HashSet<(String, String)>) -> Sweep<'a> {
        let cuts = d.json("study/R3/Handoff/cuts.json");
        let bore = |p: &Part| cuts[format!("{}_{}", m.name, p.id)]["dia"].as_f64();
        let mut by: BTreeMap<&str, Vec<(usize, Vec<Box3>)>> = BTreeMap::new();
        for (i, p) in m.parts.iter().enumerate() {
            by.entry(&p.group).or_default().push((i, solid(p, bore(p))));
        }
        let groups: Vec<Group> = by
            .into_iter()
            .map(|(name, parts)| Group { name, parts, round_shoe: shoes.contains(&(m.name.clone(), name.into())) })
            .collect();
        let still = groups.iter().map(|g| Pack::new(g.parts.iter().cloned())).collect();
        Sweep { m, groups, still, memo: HashMap::new(), deep: BTreeMap::new(), tests: 0 }
    }

    fn place(&self, to: &Move, g: usize) -> Place {
        let name = self.groups[g].name;
        let mut p = to.get(name).copied().unwrap_or(Place { d: [0.0; 3], turn: None });
        match self.m.lock.get(name) {
            Some(Lock::Pulled { by, axis, share }) => {
                let mut d = [0.0; 3];
                d[*axis] = share * to.get(by).map_or(0.0, |q| q.d[*axis]);
                Place { d, turn: None }
            }
            Some(Lock::Stays { axis, at }) if to.contains_key(name) => {
                p.d[*axis] = *at;
                p
            }
            _ => p,
        }
    }

    fn in_room(&self, t: Turn) -> Turn {
        Turn { at: three(|i| t.at[i] + self.m.origin[i]), ..t }
    }

    /// The boxes of a group that has turned.
    fn boxes(&mut self, g: usize, turn: Option<Turn>) -> Pack {
        let Some(t) = turn else { return self.still[g].clone() };
        let key = (g, t.axis, bits(t.at), (t.deg.rem_euclid(360.0) * 100.0).round() as i64);
        let (room, group) = (self.in_room(t), &self.groups[g]);
        let new = || {
            let one = |(n, b): &(usize, Vec<Box3>)| (*n, turned(&self.m.parts[*n], b, room, group.round_shoe));
            Pack::new(group.parts.iter().map(one))
        };
        self.memo.entry(key).or_insert_with(new).clone()
    }

    /// Do two groups meet in this position?
    fn look(&mut self, g: usize, h: usize, pg: Place, ph: Place) {
        let apart = minus(pg.d, ph.d);
        let together = pg.turn.is_some() && pg.turn == ph.turn;
        let (a, b, d) = if together {
            let t = pg.turn.unwrap();
            (self.still[g].clone(), self.still[h].clone(), rotate(apart, t.axis, -t.deg))
        } else {
            (self.boxes(g, pg.turn), self.boxes(h, ph.turn), apart)
        };
        self.tests += (a.boxes.len() * b.boxes.len()) as u64;
        if overlap(&shifted(&a.hull, d), &b.hull) <= TOUCH {
            return;
        }
        let mut hits = vec![];
        for (i, x) in a.boxes.iter().enumerate() {
            let x = shifted(x, d);
            hits.extend(b.boxes.iter().enumerate().map(|(j, y)| (i, j, overlap(&x, y))).filter(|h| h.2 > TOUCH));
        }
        if hits.is_empty() {
            return;
        }
        if pg.turn.is_some() != ph.turn.is_some() {
            // look again from the frame of the group that turns: a real hit shows in both
            let (x, y, d, t) =
                if let Some(t) = pg.turn { (g, h, apart, t) } else { (h, g, apart.map(|v| -v), ph.turn.unwrap()) };
            let back = Turn { deg: -t.deg, ..self.in_room(t) };
            let other = &self.groups[y];
            let seen = Pack::new(other.parts.iter().map(|(n, b)| {
                let moved: Vec<Box3> = b.iter().map(|b| shifted(b, d.map(|v| -v))).collect();
                (*n, turned(&self.m.parts[*n], &moved, back, false))
            }));
            let turns = &self.still[x].boxes;
            for (i, j, deep) in &mut hits {
                let (p, q) = if pg.turn.is_some() { (*i, *j) } else { (*j, *i) };
                *deep = deep.min(overlap(&turns[p], &seen.boxes[q]));
            }
        }
        for (i, j, deep) in hits.into_iter().filter(|h| h.2 > TOUCH) {
            let k = (a.of[i], b.of[j]);
            let old = self.deep.entry(k).or_insert(0.0);
            *old = old.max(deep);
        }
    }

    fn jobs(&mut self, jobs: &BTreeMap<String, Vec<Move>>) {
        let mut seen = HashSet::new();
        for t in jobs.values() {
            for (k, now) in t.iter().enumerate() {
                let was = if k == 0 { now } else { &t[k - 1] };
                for g in 0..self.groups.len() {
                    for h in g + 1..self.groups.len() {
                        let q = [self.place(was, g), self.place(was, h), self.place(now, g), self.place(now, h)];
                        let turn = |p: &Place| p.turn.map(|t| (t.axis, bits(t.at), t.deg.to_bits()));
                        let key = (g, h, bits(minus(q[2].d, q[3].d)), bits(minus(q[0].d, q[1].d)));
                        if seen.insert((key, q.each_ref().map(turn))) {
                            self.way(g, h, q);
                        }
                    }
                }
            }
        }
    }

    /// From one position of two groups to the next, in small steps.
    fn way(&mut self, g: usize, h: usize, [g0, h0, g1, h1]: [Place; 4]) {
        let deg = |p: Place| p.turn.map_or(0.0, |t| t.deg);
        let turn = (deg(g1) - deg(g0)).abs().max((deg(h1) - deg(h0)).abs());
        let (a, b) = (minus(g1.d, h1.d), minus(g0.d, h0.d));
        let far = (0..3).map(|i| (a[i] - b[i]).abs()).fold(0.0, f64::max);
        let n = ((far / WAY) as usize + 1).max(((turn / ANGLE) as usize + 1).min(60));
        for k in 1..=n {
            let f = k as f64 / n as f64;
            let mix = |p: Place, q: Place| Place {
                d: three(|i| p.d[i] + (q.d[i] - p.d[i]) * f),
                turn: q
                    .turn
                    .or(p.turn)
                    .map(|t| Turn { deg: if turn > 360.0 { 360.0 * f } else { deg(p) * (1.0 - f) + deg(q) * f }, ..t }),
            };
            self.look(g, h, mix(g0, g1), mix(h0, h1));
        }
    }
}

/// Two parts of one machine that meet, and why that is allowed. Without a reason it is a collision.
pub struct Hit<'a> {
    pub machine: &'a str,
    pub a: &'a Part,
    pub b: &'a Part,
    pub deep: f64,
    pub why: String,
}

/// Contacts that are the process itself, or live inside one bought item.
fn reason(table: &Rows, m: &str, a: &Part, b: &Part) -> String {
    let fits =
        |x: &str, y: &str| (a.name.contains(x) && b.name.contains(y)) || (b.name.contains(x) && a.name.contains(y));
    let known =
        |r: &&crate::table::Row| &r["machine"] == m && r["group"].is_empty() && fits(&r["part_a"], &r["part_b"]);
    if let Some(r) = table.iter().find(known) {
        return r["why"].into();
    }
    let bought = a.material == "bought" && b.material == "bought" && !a.family.is_empty() && a.family == b.family;
    if bought { "inside one bought item".into() } else { String::new() }
}

/// All contacts of all machines, and the number of box tests.
pub fn run<'a>(d: &Design, all: &'a [Machine]) -> (Vec<Hit<'a>>, u64) {
    let table = d.rows("inputs/contacts.csv");
    let shoes: HashSet<(String, String)> =
        table.iter().filter(|r| !r["group"].is_empty()).map(|r| (r["machine"].into(), r["group"].into())).collect();
    let done = side_by_side(all, workers(), |m| {
        let mut s = Sweep::new(d, m, &shoes);
        s.jobs(&motion::run(d, &m.name));
        (s.deep, s.tests)
    });
    let mut out = vec![];
    let mut tests = 0;
    for (m, (deep, n)) in all.iter().zip(done) {
        tests += n;
        out.extend(deep.into_iter().map(|((a, b), deep)| {
            let (a, b) = (&m.parts[a], &m.parts[b]);
            Hit { machine: &m.name, a, b, deep, why: reason(&table, &m.name, a, b) }
        }));
    }
    (out, tests)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_quarter_turn_swaps_the_sides() {
        let p = Part { shape: "box".into(), centre: [10.0, 0.0, 0.0], size: [4.0, 2.0, 1.0], ..Part::default() };
        let b = turned(&p, &[corners(&p)], Turn { axis: 2, at: [0.0; 3], deg: 90.0 }, false)[0];
        let near = |a: P3, b: P3| a.iter().zip(b).all(|(x, y)| (x - y).abs() < 1e-9);
        assert!(near(b.0, [-1.0, 8.0, -0.5]) && near(b.1, [1.0, 12.0, 0.5]), "{b:?}");
    }

    #[test]
    fn a_wheel_that_turns_stays_as_it_is() {
        let p = Part { shape: "z".into(), centre: [5.0, 5.0, 0.0], size: [4.0, 4.0, 1.0], ..Part::default() };
        let t = Turn { axis: 2, at: [5.0, 5.0, 0.0], deg: 45.0 };
        assert_eq!(turned(&p, &[corners(&p)], t, false)[0], corners(&p));
    }

    #[test]
    fn a_ring_is_open_in_the_middle() {
        let p = Part { shape: "ring".into(), size: [20.0, 20.0, 5.0], ..Part::default() };
        let pin = ([-3.0, -3.0, -9.0], [3.0, 3.0, 9.0]);
        assert!(solid(&p, Some(10.0)).iter().all(|b| overlap(b, &pin) < TOUCH));
        assert!(solid(&p, Some(6.0)).iter().any(|b| overlap(b, &pin) > TOUCH));
    }
}
