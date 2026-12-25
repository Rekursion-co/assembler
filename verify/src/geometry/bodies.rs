//! The parts of all machines as boxes: first as the study drew them, then with the real drives, slides and brackets in their place.

use std::collections::{HashMap, HashSet};

use serde_json::Value;

use super::motion::P3;
use crate::table::{Design, array, floats, re, text};

#[derive(Clone, Debug, Default)]
pub struct Part {
    pub id: String,
    pub name: String,
    pub shape: String, // box, ring, or the axis of a round part
    pub centre: P3,
    pub size: P3,
    pub material: String,
    pub family: String, // parts of one bought item have the same
    pub group: String,  // moves as one
    pub payload: bool,  // the work, not the machine
    pub role: String,   // bodies of drives only
    pub of: (String, String),
}

/// How a group is tied to a direction.
#[derive(Clone, Debug)]
pub enum Lock {
    Stays { axis: usize, at: f64 },
    Pulled { by: String, axis: usize, share: f64 }, // the second stage of a slide, by a belt loop
}

#[derive(Clone, Debug, Default)]
pub struct Machine {
    pub name: String,
    pub parts: Vec<Part>,
    pub origin: P3,
    pub lock: HashMap<String, Lock>,
}

/// A body has several drawn parts: `Tank wall 1`, `Tank wall 2`.
pub fn bare(name: &str) -> String {
    re(r" (wall|body|web) ?\d+.*").replace_all(name, "").into_owned()
}

fn p3(v: &Value) -> P3 {
    floats(v).try_into().unwrap_or_else(|v| panic!("not a place: {v:?}"))
}

fn between(lo: P3, hi: P3) -> (P3, P3) {
    (std::array::from_fn(|i| (lo[i] + hi[i]) / 2.0), std::array::from_fn(|i| hi[i] - lo[i]))
}

/// The machines as the study drew them, in the order of their names.
pub fn machines(d: &Design) -> Vec<Machine> {
    let j = d.json("data/source.json");
    let part = |p: &Value| Part {
        id: text(&p["id"]).into(),
        name: text(&p["name"]).into(),
        shape: text(&p["shape"]).into(),
        centre: p3(&p["centre"]),
        size: p3(&p["size"]),
        material: text(&p["material"]).into(),
        family: text(&p["family"]).into(),
        group: text(&p["group"]).into(),
        payload: p["payload"].as_bool().unwrap_or(false),
        ..Part::default()
    };
    let lock = |v: &Value| match array(v) {
        [by, axis, share] => {
            Lock::Pulled { by: text(by).into(), axis: axis.as_u64().unwrap() as usize, share: share.as_f64().unwrap() }
        }
        [axis, at] => Lock::Stays { axis: axis.as_u64().unwrap() as usize, at: at.as_f64().unwrap() },
        _ => panic!("a lock with two or three values, not {v}"),
    };
    let one = |(name, q): (&String, &Value)| Machine {
        name: name.clone(),
        parts: array(&q["parts"]).iter().map(part).collect(),
        origin: p3(&q["offset"]),
        lock: q["lock"].as_object().map_or(HashMap::new(), |l| l.iter().map(|(g, v)| (g.clone(), lock(v))).collect()),
    };
    let mut all: Vec<Machine> = j.as_object().expect("machines").iter().map(one).collect();
    all.sort_by(|a, b| a.name.cmp(&b.name));
    all
}

/// Rotary drives, presses, feeders, conveyors and small pieces with drawings of their own.
pub fn units(d: &Design) -> Vec<Value> {
    ["Units/units.json", "Units/feeds.json"].iter().flat_map(|f| array(&d.json(f)).to_vec()).collect()
}

/// Those that take the place of drawn parts.
fn own(d: &Design) -> Vec<Value> {
    units(d).into_iter().filter(|e| e["free"] != true).collect()
}

fn names(v: &Value) -> HashSet<String> {
    array(v).iter().map(|n| text(n).to_string()).collect()
}

/// Drawn parts whose place a real drive or unit takes: machine -> ids.
pub fn replaced(d: &Design, all: &[Machine]) -> HashMap<String, HashSet<String>> {
    let mut out: HashMap<String, HashSet<String>> = HashMap::new();
    for r in array(&d.json("data/stages.json")).iter().filter(|r| !array(&r["_solids"]).is_empty()) {
        out.entry(text(&r["machine"]).into()).or_default().extend(names(&r["_mem"]));
    }
    for e in own(d) {
        let away = names(&e["replaces"]);
        take(&mut out, all, text(&e["machine"]), |p| away.contains(&p.name) || away.contains(&bare(&p.name)));
    }
    out
}

fn take(out: &mut HashMap<String, HashSet<String>>, all: &[Machine], machine: &str, gone: impl Fn(&Part) -> bool) {
    let m = all.iter().find(|m| m.name == machine).unwrap_or_else(|| panic!("no machine {machine}"));
    out.entry(machine.into()).or_default().extend(m.parts.iter().filter(|p| gone(p)).map(|p| p.id.clone()));
}

/// The same, and what the small slides replace.
pub fn built(d: &Design, all: &[Machine]) -> HashMap<String, HashSet<String>> {
    let mut out = replaced(d, all);
    let mut away: HashMap<String, HashSet<String>> = HashMap::new();
    for e in array(&d.json("Slides/plan.json")) {
        away.entry(text(&e["machine"]).into()).or_default().insert(text(&e["item"]).into());
    }
    for e in array(&d.json("Slides/own.json")) {
        away.entry(text(&e["machine"]).into()).or_default().extend(names(&e["replaces"]));
    }
    for (m, away) in away {
        take(&mut out, all, &m, |p| !p.payload && (away.contains(&p.name) || away.contains(&bare(&p.name))));
    }
    out
}

/// Rails, screws, motors, bands and brackets of all drives that are built from parts: machine -> bodies.
pub fn drives(d: &Design) -> HashMap<String, Vec<Part>> {
    let mut out: HashMap<String, Vec<Part>> = HashMap::new();
    let mut add = |machine: &str, lo: P3, hi: P3, group: &str, name: String, role: &str, of: (&str, &str)| {
        let list = out.entry(machine.into()).or_default();
        let (centre, size) = between(lo, hi);
        list.push(Part {
            id: format!("~{}", list.len()),
            name,
            shape: "box".into(),
            centre,
            size,
            material: "stage".into(),
            group: group.into(),
            role: role.into(),
            of: (of.0.into(), of.1.into()),
            ..Part::default()
        });
    };
    let six = |b: &Value| -> (P3, P3) {
        let v = floats(b);
        ([v[0], v[1], v[2]], [v[3], v[4], v[5]])
    };
    for r in array(&d.json("data/stages.json")) {
        let of = (text(&r["axis"]), text(&r["item"]));
        for s in array(&r["_solids"]) {
            let role = text(&s["role"]);
            let name = format!("{} {role}", of.1);
            add(text(&r["machine"]), p3(&s["lo"]), p3(&s["hi"]), text(&s["group"]), name, role, of);
        }
    }
    for b in array(&d.json("Stages/bands.json")) {
        let of = (text(&b["axis"]), text(&b["item"]));
        for (lo, hi) in array(&b["boxes"]).iter().map(six) {
            add(text(&b["machine"]), lo, hi, text(&b["group"]), format!("band of {}", of.1), "band", of);
        }
    }
    let brackets = d.rows("Stages/adapters.csv");
    let brackets: HashMap<&str, _> = brackets.iter().map(|r| (&r["no"], r)).collect();
    for (no, s) in d.json("Stages/shapes.json").as_object().expect("brackets") {
        let r = brackets.get(no.as_str()).unwrap_or_else(|| panic!("{no} is not in adapters.csv"));
        let name = format!("{no} {} {}", &r["item"], &r["role"]);
        for (lo, hi) in array(&s["add"]).iter().map(six) {
            add(&r["machine"], lo, hi, &r["group"], name.clone(), "piece", (&r["axis"], &r["item"]));
        }
    }
    out
}
