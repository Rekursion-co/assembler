//! Screws and joints: does the screw fit, and is anything fixed that has to move?

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};

use serde_json::Value;

use super::Answer;
use super::bodies;
use crate::table::{Design, Row, array, axis, re};

/// These may slide or turn.
const MOVES: [&str; 12] = [
    "plain slide",
    "rests",
    "contact land",
    "workpiece",
    "probe seat",
    "ball bearing",
    "moving contact",
    "threaded stud",
    "actuator rod",
    "keyed shaft end",
    "work rests here",
    "shaft fit",
];

/// Every machine screw: does its head sit on material in front of the part that holds the thread, and does its length fit?
/// Thread of 0.7 of the screw size is enough: a plate of 2 mm gives an M2.5 four turns, and those joints carry a few newtons.
pub fn grip(d: &Design) -> Answer {
    let mut bad: BTreeMap<String, String> = BTreeMap::new();
    let mut n = 0;
    for (m, file) in d.of_machines(r"^joints\.csv$") {
        let joints = d.rows(&file);
        let joints: HashMap<&str, &Row> = joints.iter().map(|r| (&r["key"], r)).collect();
        let holes = d.rows(&format!("Machines/{m}/holes.csv"));
        let mine =
            |h: &&Row| !h["joint"].contains("-BR") && !h["joint"].contains("-OH") && joints.contains_key(&h["joint"]);
        let mut threads: HashMap<&str, Vec<&Row>> = HashMap::new();
        for h in holes.iter().filter(mine).filter(|h| &h["kind"] == "tapped") {
            threads.entry(&h["joint"]).or_default().push(h);
        }
        for h in holes.iter().filter(mine).filter(|h| &h["kind"] == "clearance") {
            let along = axis(&h["axis"]);
            let at = h.xyz();
            let faces = |t: &&&Row| {
                h["axis"] == t["axis"] && (0..3).filter(|i| *i != along).all(|i| (t.xyz()[i] - at[i]).abs() < 0.2)
            };
            let Some(thread) = threads.get(&h["joint"]).and_then(|t| t.iter().find(faces)) else { continue };
            n += 1;
            let sunk = if h["style"].starts_with("counterb") { h.f("cbore_depth") } else { 0.0 };
            let grip = (thread.xyz()[along] - at[along]) * h.f("into") - sunk;
            let j = joints[&h["joint"]];
            let length = j["screw"].split('x').nth(1).map(crate::table::num);
            let bite = length.unwrap_or(99.0) - grip.max(0.0);
            let size = if h["M"].is_empty() { 4.0 } else { h.f("M") };
            if grip < 1.0 || (bite < 0.7 * size && length.is_some()) || bite > thread.f("depth") + 0.6 {
                let key = format!("{m} | {} | {} | {} {}", &j["name_a"], &j["name_b"], &j["screw"], &h["style"]);
                bad.entry(key)
                    .or_insert(format!("grip {grip:.1}, thread used {bite:.1}, hole {} mm", &thread["depth"]));
            }
        }
    }
    Answer { bad: bad.iter().map(|(k, v)| format!("{k} | {v}")).collect(), seen: format!("{n} screws") }
}

/// Is anything screwed, glued or made in one piece although its two sides move against each other?
pub fn fixed(d: &Design) -> Answer {
    let source = d.json("data/source.json");
    let bare = |n: &str| re(r" (wall|body|web) ?\d+").replace_all(n, "").into_owned();
    let mut driven: HashMap<String, HashSet<String>> = HashMap::new(); // a drive holds its load on the carriage, that is meant to move
    for x in d.rows("data/axes.csv").iter().filter(|x| !x["motor"].is_empty()) {
        driven.entry(x["machine"].into()).or_default().extend(x["items"].split(", ").map(bare));
    }
    let (mut bad, mut n) = (BTreeSet::new(), 0);
    for m in bodies::machines(d) {
        let q = &source[&m.name];
        let parts: HashMap<&str, &bodies::Part> = m.parts.iter().map(|p| (p.id.as_str(), p)).collect();
        let place = |pose: &Value, g: &str| -> [f64; 3] {
            let v = array(&pose[g]);
            std::array::from_fn(|i| v.get(i).and_then(Value::as_f64).unwrap_or(0.0))
        };
        let apart = |a: &str, b: &str| {
            let one = |p: &Value| place(p, a).iter().zip(place(p, b)).map(|(x, y)| (x - y).abs()).fold(0.0, f64::max);
            array(&q["poses"]).iter().map(one).fold(0.0, f64::max)
        };
        for j in d.rows(&format!("Machines/{}/joints.csv", m.name)).iter().filter(|j| !MOVES.contains(&&j["type"])) {
            let (Some(a), Some(b)) = (parts.get(&j["part_a"]), parts.get(&j["part_b"])) else { continue };
            if a.group == b.group || a.payload || b.payload {
                continue;
            }
            n += 1;
            let way = apart(&a.group, &b.group);
            let turns = q["spin"][&a.group] != q["spin"][&b.group];
            let drive = [a, b].iter().any(|p| driven.get(&m.name).is_some_and(|l| l.contains(&bare(&p.name))));
            if (way > 0.3 || turns) && !drive {
                let how = format!("{} {}", &j["type"], &j["screw"]);
                bad.insert(format!(
                    "{} | {} | {} | {} | {how} | moves {way:.1} mm{}",
                    m.name,
                    &j["key"],
                    a.name,
                    b.name,
                    if turns { " and turns" } else { "" }
                ));
            }
        }
    }
    Answer { bad: bad.into_iter().collect(), seen: format!("{n} joints between groups that move") }
}
