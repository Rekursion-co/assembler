//! Takes the drawn drives out of every machine, puts the real rails, screws, motors and brackets in, and drives the recorded motion again.
//! Then it looks at every new body against the parts of its own group.

use std::collections::{BTreeMap, HashMap};

use super::Answer;
use super::bodies::{self, Machine, Part};
use super::sweep::{self, TOUCH, corners, overlap};
use crate::table::Design;

/// Contacts that are the mechanism itself, within one drive.
const MESH: [(&str, &str); 14] = [
    ("rail", "carriage"),
    ("unit", "carriage"),
    ("screw line", "nut"),
    ("rack", "pinion"),
    ("belt loop", "belt clamp"),
    ("motor", "cover"),
    ("screw line", "cover"),
    ("unit", "cover"),
    ("gearbox", "pinion"),
    ("gearbox", "motor"),
    ("pinion", "motor"),
    ("fixed block", "cover"),
    ("fixed block", "motor"),
    ("free block", "cover"),
];

fn new(p: &Part) -> bool {
    p.id.starts_with('~')
}

/// Two bodies of one drive that must touch: teeth, balls, a belt in its clamp.
fn works(a: &Part, b: &Part, deep: f64) -> bool {
    if !new(a) || !new(b) {
        return false;
    }
    let is = |x: &str, y: &str| (a.role == x && b.role == y) || (a.role == y && b.role == x);
    let one =
        a.of == b.of && (is("piece", "piece") || is("pulley block", "belt loop") || MESH.iter().any(|(x, y)| is(x, y)));
    let first = |p: &Part| p.of.1.replace(" second stage", "");
    let clamp = [&a.role, &b.role].iter().any(|r| *r == "belt clamp" || *r == "carriage");
    one || (a.of.0 == b.of.0 && first(a) == first(b) && clamp && deep < 0.6)
}

pub fn run(d: &Design) -> Answer {
    let drawn = bodies::machines(d);
    let gone = bodies::replaced(d, &drawn);
    let mut real = bodies::drives(d);
    let bodies: usize = real.values().map(Vec::len).sum();
    let mut all: Vec<Machine> = drawn.into_iter().filter(|m| real.contains_key(&m.name)).collect();
    for m in &mut all {
        let away = &gone[&m.name];
        m.parts.retain(|p| p.payload || !away.contains(&p.id));
        m.parts.append(real.get_mut(&m.name).unwrap());
    }
    let (hits, tests) = sweep::run(d, &all);
    let mut contacts = 0;
    let mut worst: BTreeMap<[&str; 5], f64> = BTreeMap::new();
    for h in hits.iter().filter(|h| new(h.a) || new(h.b)) {
        if works(h.a, h.b, h.deep) {
            contacts += 1;
            continue;
        }
        let old = worst.entry([h.machine, &h.a.name, &h.a.group, &h.b.name, &h.b.group]).or_insert(0.0);
        *old = old.max(h.deep);
    }
    let mut bad: Vec<String> =
        worst.iter().map(|([m, a, g, b, h], deep)| format!("{m} | {a} @{g} | {b} @{h} | {deep:.2} mm")).collect();
    for m in &all {
        bad.extend(standing(m));
    }
    Answer {
        bad,
        seen: format!(
            "{bodies} bodies and brackets, {:.1} million box tests, {contacts} working contacts",
            tests as f64 / 1e6
        ),
    }
}

/// New bodies against everything else in their own group: these never move against each other, so one look is enough.
fn standing(m: &Machine) -> Vec<String> {
    let mut by: HashMap<&str, Vec<&Part>> = HashMap::new();
    m.parts.iter().for_each(|p| by.entry(&p.group).or_default().push(p));
    let mut out = vec![];
    for (group, parts) in by {
        for (i, a) in parts.iter().enumerate().filter(|(_, p)| new(p)) {
            for (j, b) in parts.iter().enumerate() {
                let one = new(b) && (j < i || a.of == b.of || (a.role == "piece" && b.role == "piece"));
                if i == j || one || b.payload || b.shape == "ring" {
                    continue;
                }
                let deep = overlap(&corners(a), &corners(b));
                if deep > TOUCH {
                    out.push(format!("{} | {} | {} @{group} | {deep:.2} mm", m.name, a.name, b.name));
                }
            }
        }
    }
    out.sort();
    out
}
