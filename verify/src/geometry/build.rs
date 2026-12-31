//! Can it be built in the order of the list? Follows Machines/*/brackets.csv from the first row to the last and lets each machine grow.
//! At every screw it asks the parts that hang together by then: does the tool that the list names get to the head?
//! The parts of a drive hang together from the start, unless a row of the list says when the drive is put together.
//!
//! The order comes from design/src/undo.py, which goes the other way: it takes the finished machine apart.

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};

use serde_json::Value;

use super::Answer;
use super::bodies::{self, Part};
use super::holding::Ties;
use super::motion::P3;
use crate::table::{Design, Row, array, axis, num, numbers, re, text};

/// A bit in a hole of 9 mm, and behind it a body of 50 x 50 x 180 mm. How far the bit may stand out.
const BIT: f64 = 4.5;
const BODY: (f64, f64) = (25.0, 180.0);
const BITS: [f64; 3] = [50.0, 100.0, 200.0];
/// Room for the short end of a hand key and the hand, before the head.
const KEY: f64 = 45.0;
/// The row at which a drive goes together that could not be fitted in one piece.
const TOGETHER: &str = "put the drive together";
/// Joints where two parts only touch.
const LOOSE: [&str; 7] =
    ["contact land", "plain slide", "work rests here", "probe seat", "moving contact", "rests", "workpiece"];
/// A body closer than this only touches.
const TOUCH: f64 = 0.05;

struct Body {
    node: String,
    group: String,
    lo: P3,
    hi: P3,
}

struct Screw {
    names: (String, String),
    nodes: (Vec<String>, Vec<String>),
    /// The place as the list writes it, and the seat of the head: the bottom of its counterbore.
    at: P3,
    seat: P3,
    along: usize,
    into: f64,
    size: f64,
    sunk: f64,
    listed: bool,
}

fn head(size: f64) -> f64 {
    match size {
        s if s <= 2.0 => 3.8,
        s if s <= 2.5 => 4.5,
        s if s <= 3.0 => 5.5,
        s if s <= 4.0 => 7.0,
        s if s <= 5.0 => 8.5,
        s if s <= 6.0 => 10.0,
        _ => 13.0,
    }
}

fn node_of(p: &Part) -> String {
    match p.role.as_str() {
        "" => format!("p{}", p.id),
        "piece" => p.name.split(' ').next().unwrap_or("").to_string(),
        role => format!("{role} of {}", p.of.1),
    }
}

/// How far a point lies outside a body.
fn gap(b: &Body, p: &P3) -> f64 {
    let far = [0, 1, 2].map(|k| (b.lo[k] - p[k]).max(p[k] - b.hi[k]).max(0.0));
    far.iter().map(|v| v * v).sum::<f64>().sqrt()
}

/// The bodies on one side of a screw. A part and its plate go together, but of several brackets it goes into one: the nearest.
fn through<'a>(there: &[Body], name: &str, nodes: &'a [String], s: &Screw, off: f64) -> Vec<&'a String> {
    if name.contains(" with ") || nodes.len() < 2 {
        return nodes.iter().collect();
    }
    let mut p = s.at;
    p[s.along] += off * s.into;
    let near = |n: &String| there.iter().filter(|b| b.node == *n).map(|b| gap(b, &p)).fold(f64::INFINITY, f64::min);
    nodes.iter().min_by_key(|n| (near(n) * 100.0).round() as u64).into_iter().collect()
}

pub fn run(d: &Design) -> Answer {
    let all = bodies::machines(d);
    let (gone, drives, units) = (bodies::replaced(d, &all), bodies::drives(d), bodies::units(d));
    let source = d.json("data/source.json");
    let (mut bad, mut screws, mut keys, mut rows) = (vec![], 0, 0, 0);
    for m in &all {
        let file = format!("Machines/{}/brackets.csv", m.name);
        let Some(list) = d.rows_if(&file) else {
            bad.push(format!("{} | no list for the build", m.name));
            continue;
        };
        // everything that stands there in the end
        let soft = re("hose|cable|tail");
        let work = |p: &Part| p.payload && p.group != "fixed"; // the work and its carriers. A floor track is fixed
        let away = |p: &Part| {
            gone.get(&m.name).is_some_and(|g| g.contains(&p.id)) || p.material == "rubber" && soft.is_match(&p.name)
        };
        let mut there: Vec<Body> = vec![];
        let mut sets: BTreeMap<(String, String), BTreeSet<String>> = BTreeMap::new(); // the bodies of each drive and unit
        for p in m.parts.iter().filter(|p| !away(p)).chain(drives.get(&m.name).into_iter().flatten()) {
            let half = p.size.map(|v| v / 2.0);
            let (lo, hi) = ([0, 1, 2].map(|k| p.centre[k] - half[k]), [0, 1, 2].map(|k| p.centre[k] + half[k]));
            if !matches!(p.role.as_str(), "" | "piece") {
                sets.entry(p.of.clone()).or_default().insert(node_of(p));
            }
            there.push(Body { node: node_of(p), group: p.group.clone(), lo, hi });
        }
        for e in units.iter().filter(|e| text(&e["machine"]) == m.name && e["free"] != true) {
            for b in array(&e["boxes"]) {
                let whole = [b["box"].clone()];
                let cells = if array(&b["cells"]).is_empty() { &whole } else { array(&b["cells"]) };
                for c in cells {
                    let at = |i: usize| [0, 1, 2].map(|k| c[i][k].as_f64().unwrap_or(f64::NAN));
                    let node = format!("{} {}", text(&e["name"]), text(&b["name"]));
                    let axis = if text(&e["axis"]).is_empty() { text(&e["name"]) } else { text(&e["axis"]) };
                    sets.entry((axis.into(), text(&e["item"]).into())).or_default().insert(node.clone());
                    there.push(Body { node, group: text(&b["group"]).into(), lo: at(0), hi: at(1) });
                }
            }
        }
        // what is one piece from the start
        let mut t = Ties::default();
        for r in d.rows(&format!("Machines/{}/parts.csv", m.name)).iter() {
            let ids: Vec<&str> = r["ids"].split_whitespace().collect();
            ids.iter().skip(1).for_each(|i| t.tie(&format!("p{}", ids[0]), &format!("p{i}")));
        }
        for r in d.rows("data/welds.csv").iter().filter(|r| r["machine"] == *m.name) {
            t.tie(&format!("p{}", &r["id_a"]), &format!("p{}", &r["id_b"]));
        }
        for pair in array(&d.json("Stages/one_piece.json")) {
            t.tie(text(&pair[0]), text(&pair[1]));
        }
        let joints = d.rows(&format!("Machines/{}/joints.csv", m.name));
        joints.iter().filter(|j| &j["type"] == "one piece").for_each(|j| {
            t.tie(&format!("p{}", &j["part_a"]), &format!("p{}", &j["part_b"]));
        });
        let solid = t.clone();
        let nodes = |name: &str| -> Vec<String> {
            let with = re(r" with (J\d+)$");
            let mut out: Vec<String> = with.captures(name).map(|c| c[1].to_string()).into_iter().collect();
            let rest = with.replace(name, "");
            let of = |x: &str| -> Vec<String> {
                let named = |goods: bool| {
                    let drawn = m.parts.iter().filter(move |p| p.name == x && work(p) == goods && !away(p));
                    drawn.map(|p| format!("p{}", p.id)).collect::<Vec<String>>()
                };
                let mut v = named(false);
                if v.is_empty() && there.iter().any(|b| b.node == x) {
                    v.push(x.into());
                }
                if v.is_empty() {
                    v = named(true);
                }
                v
            };
            let whole = of(&rest);
            out.extend(if whole.is_empty() { rest.split('+').flat_map(of).collect() } else { whole });
            out
        };
        let none = HashSet::new();
        let old = gone.get(&m.name).unwrap_or(&none);
        let mut due = wanted(d, &m.name, &joints, old, &nodes, &mut bad);
        let poses: Vec<HashMap<&str, P3>> = std::iter::once(HashMap::new())
            .chain(array(&source[&m.name]["poses"]).iter().map(|p| {
                let place = |v: &Value| [0, 1, 2].map(|k| v[k].as_f64().unwrap_or(0.0));
                p.as_object().expect("groups").iter().map(|(g, v)| (g.as_str(), place(v))).collect()
            }))
            .collect();
        let whole = |t: &mut Ties, of: &(String, String)| {
            let v: Vec<&String> = sets[of].iter().collect();
            v.iter().skip(1).for_each(|x| t.tie(v[0], x));
        };
        let later: BTreeSet<&str> = list.iter().filter(|r| &r["do"] == TOGETHER).map(|r| &r["part"]).collect();
        sets.keys().filter(|of| !later.contains(of.1.as_str())).for_each(|of| whole(&mut t, of));
        // plugs, bearings, glue and guides hold from the start too, unless a row names them
        let known = |x: &str| there.iter().any(|b| b.node == x);
        let group = |x: &str| there.iter().find(|b| b.node == x).map(|b| b.group.clone());
        let mut plugs = vec![];
        for j in joints.iter().filter(|j| &j["replaced"] != "yes") {
            let ((a, name_a), (b, name_b)) = (side(j, "a", old), side(j, "b", old));
            let guide = &j["type"] == "plain slide" && j["fit"].is_empty() && group(&a) != group(&b);
            let holds = !LOOSE.contains(&&j["type"]) && !matches!(&j["type"], "screw" | "one piece");
            if known(&a) && known(&b) && (guide || holds) {
                plugs.push((name_a, name_b, a, b));
            }
        }
        let named = |r: &Row, p: &(String, String, String, String)| r["part"] == p.0 && r["onto"] == p.1;
        let now = |r: &Row| matches!(&r["do"], "put together now" | "glue in the machine");
        plugs.iter().filter(|p| !list.iter().any(|r| now(r) && named(r, p))).for_each(|p| t.tie(&p.2, &p.3));
        rows += list.len();
        for r in list.iter() {
            if &r["do"] == TOGETHER {
                let mut found = false;
                for of in sets.keys().filter(|of| of.1 == r["part"]) {
                    found = true;
                    whole(&mut t, of);
                }
                if !found {
                    bad.push(format!("{} | step {} | no drive is called {}", m.name, &r["step"], &r["part"]));
                }
                continue;
            }
            if now(r) {
                plugs.iter().filter(|p| named(r, p)).for_each(|p| t.tie(&p.2, &p.3));
            }
            let (a, b) = (nodes(&r["part"]), nodes(&r["onto"]));
            if &r["do"] != "screw on" {
                if ["glue", "join", "clamp"].iter().any(|w| r["do"].starts_with(w)) {
                    a.iter().for_each(|x| b.iter().for_each(|y| t.tie(x, y)));
                }
                continue;
            }
            let mut now = vec![];
            for at in r["at"].split(") (") {
                let p = numbers(at.trim_matches(['(', ')']), &[',', ' ']);
                let same = |s: &Screw| {
                    s.names == (r["part"].into(), r["onto"].into())
                        && (0..3).all(|k| (s.at[k] - p.get(k).copied().unwrap_or(f64::NAN)).abs() < 0.02)
                };
                match due.iter().position(|s| !s.listed && same(s)) {
                    Some(i) => {
                        due[i].listed = true;
                        now.push(i);
                    }
                    None => bad.push(format!("{} | step {} | no such screw at ({at})", m.name, &r["step"])),
                }
            }
            for &i in &now {
                let s = &due[i];
                let mut held = through(&there, &s.names.0, &s.nodes.0, s, -1.0);
                held.extend(through(&there, &s.names.1, &s.nodes.1, s, 1.0));
                held.iter().skip(1).for_each(|x| t.tie(held[0], x));
            }
            let mut by_hand = 0;
            for &i in &now {
                let s = &due[i];
                screws += 1;
                let mine: BTreeSet<String> = s.nodes.0.iter().map(|x| solid.root(x)).collect();
                let root = t.root(&s.nodes.0[0]);
                let here: Vec<(&Body, bool)> = there
                    .iter()
                    .filter(|b| t.root(&b.node) == root)
                    .map(|b| (b, mine.contains(&solid.root(&b.node))))
                    .collect();
                // a belt has two clamps with one name, one on each side: the nearer one counts
                let mine = there.iter().filter(|b| b.node == s.nodes.0[0]);
                let own = mine
                    .min_by(|a, b| gap(a, &s.seat).total_cmp(&gap(b, &s.seat)))
                    .map_or("fixed", |b| b.group.as_str());
                if !poses.iter().any(|p| driver(s, &here, own, p)) {
                    by_hand += 1;
                    if !poses.iter().any(|p| key(s, &here, own, p)) {
                        let what = format!("{} on {}", &r["part"], &r["onto"]);
                        bad.push(format!("{} | step {} | {what} | no tool gets there", m.name, &r["step"]));
                    }
                }
            }
            let said = match &r["tool"] {
                "screwdriver" => 0,
                "hand key" => now.len(),
                t => t.split(' ').nth(3).map_or(0, |n| num(n) as usize),
            };
            keys += said;
            if by_hand > said {
                let what = format!("{} on {}", &r["part"], &r["onto"]);
                bad.push(format!(
                    "{} | step {} | {what} | {by_hand} screws need the hand key, the list says {said}",
                    m.name, &r["step"]
                ));
            }
        }
        let lost = due.iter().filter(|s| !s.listed);
        bad.extend(lost.map(|s| format!("{} | a screw of {} on {} is not in the list", m.name, s.names.0, s.names.1)));
    }
    Answer {
        bad,
        seen: format!("{screws} screws in {rows} rows of {} machines, {keys} of them for the hand key", all.len()),
    }
}

/// The body on one side of a joint, and its name in the lists. Where a bracket has taken the screws of a drawn part, it is that bracket.
fn side(j: &Row, s: &str, old: &HashSet<String>) -> (String, String) {
    let (id, by) = (&j[format!("part_{s}").as_str()], &j["replaced"]);
    if old.contains(id) && !matches!(by, "" | "yes") {
        return (by.into(), by.into());
    }
    (format!("p{id}"), j[format!("name_{s}").as_str()].into())
}

/// Every screw that the machine really has.
fn wanted(
    d: &Design,
    m: &str,
    joints: &[Row],
    old: &HashSet<String>,
    nodes: &dyn Fn(&str) -> Vec<String>,
    bad: &mut Vec<String>,
) -> Vec<Screw> {
    let mut out = vec![];
    for r in d.rows("Stages/fixings.csv").iter().filter(|r| &r["machine"] == m) {
        let (along, into) = (axis(&r["along"]), r.f("into"));
        let mut seat = r.xyz();
        seat[along] -= into * r.f("clear_mm");
        let two = (nodes(&r["clear_part"]), nodes(&r["thread_part"]));
        if two.0.is_empty() || two.1.is_empty() {
            bad.push(format!("{m} | {} on {} | no body has this name", &r["clear_part"], &r["thread_part"]));
            continue;
        }
        out.push(Screw {
            names: (r["clear_part"].into(), r["thread_part"].into()),
            nodes: two,
            at: r.xyz(),
            seat,
            along,
            into,
            size: r.f("M"),
            sunk: r.f("sunk_mm"),
            listed: false,
        });
    }
    let named: HashMap<&str, &Row> = joints.iter().map(|j| (&j["key"], j)).collect();
    let holes = d.rows(&format!("Machines/{m}/holes.csv"));
    for h in holes.iter().filter(|h| named.get(&h["joint"]).is_some_and(|j| &j["replaced"] == "yes")) {
        bad.push(format!("{m} | {} | a hole for {}, but its drive is replaced", &h["name"], &h["joint"]));
    }
    let deep: HashMap<(&str, &str), f64> = holes
        .iter()
        .filter(|h| &h["kind"] == "clearance" && h["style"].starts_with("counterb"))
        .map(|h| ((&h["joint"], &h["part"]), h.f("cbore_depth")))
        .collect();
    for r in d.rows(&format!("Machines/{m}/screws.csv")).iter().filter(|r| &r["replaced"] != "yes") {
        let Some(j) = named.get(&r["joint"]) else { continue };
        let (a, b) = (side(j, "a", old), side(j, "b", old));
        let (head, thread) = if r["head_part"] == j["part_a"] { (&a.0, &b.0) } else { (&b.0, &a.0) };
        let (along, into) = (axis(&r["axis"]), -r.f("driver_side"));
        let sunk = deep.get(&(&r["joint"], &r["head_part"])).copied().unwrap_or(0.0);
        let mut seat = r.xyz();
        seat[along] += into * sunk;
        out.push(Screw {
            nodes: (vec![head.clone()], vec![thread.clone()]),
            names: (a.1, b.1),
            at: r.xyz(),
            seat,
            along,
            into,
            size: r.f("M"),
            sunk,
            listed: false,
        });
    }
    out
}

/// Is a square rod free that begins `from` before the seat of the head and ends at `to`?
fn free(
    s: &Screw,
    here: &[(&Body, bool)],
    own: &str,
    pose: &HashMap<&str, P3>,
    half: f64,
    (from, to): (f64, f64),
    own_too: bool,
) -> bool {
    let place = |g: &str| pose.get(g).copied().unwrap_or([0.0; 3]);
    let mine = place(own);
    let (mut lo, mut hi) = (s.seat.map(|v| v - half), s.seat.map(|v| v + half));
    let (a, b) = (s.seat[s.along] - s.into * from, s.seat[s.along] - s.into * to);
    (lo[s.along], hi[s.along]) = (a.min(b), a.max(b));
    !here.iter().filter(|(_, is_own)| own_too || !is_own).any(|(b, _)| {
        let at = place(&b.group);
        (0..3).all(|k| b.lo[k] + at[k] - mine[k] < hi[k] - TOUCH && b.hi[k] + at[k] - mine[k] > lo[k] + TOUCH)
    })
}

fn driver(s: &Screw, here: &[(&Body, bool)], own: &str, pose: &HashMap<&str, P3>) -> bool {
    BITS.iter().any(|bit| {
        let out = s.size + bit; // the bit begins on the head, however deep that sits
        free(s, here, own, pose, BIT, (0.0, out), false) && free(s, here, own, pose, BODY.0, (out, out + BODY.1), true)
    }) && key(s, here, own, pose)
}

fn key(s: &Screw, here: &[(&Body, bool)], own: &str, pose: &HashMap<&str, P3>) -> bool {
    free(s, here, own, pose, head(s.size) / 2.0 + 0.2, (0.0, s.sunk + s.size + KEY), false)
}
