//! Guides and fits: does a slide stay in its guide, does it stick, do sizes on both sides of a joint agree?

use std::collections::{BTreeMap, HashMap};

use serde_json::Value;

use crate::judge::{Finding, Worst, missing, most, none};
use crate::table::{Design, Row, Rows, array, floats, re, text};

const FRICTION: f64 = 0.15; // steel in aluminium or bronze, dry
const ROLLING: f64 = 0.01; // carriage with balls on a rail, with seals
const HOUSING_LOSS: f64 = 9.5; // mm of housing depth the guide pins cannot use, from design/src/slides.py
const BUSH: f64 = 10.0; // mm, length of the bronze bushes
const STEPS: [&str; 5] = ["fix the first rail", "run the travel", "tighten the second rail", "shim", "glue"];
const PLAY: f64 = 0.2; // mm a rail can move sideways in its screw holes
const FOIL: &str = "0.02"; // mm, thinnest gap that is worth filling

type Box3 = [Vec<f64>; 2];

fn box3(v: &Value) -> Box3 {
    [floats(&v[0]), floats(&v[1])]
}

/// Common length of two boxes along one axis.
fn overlap(a: &Box3, b: &Box3, k: usize) -> f64 {
    (a[1][k].min(b[1][k]) - a[0][k].max(b[0][k])).max(0.0)
}

fn moved(b: &Box3, k: usize, way: f64) -> Box3 {
    let mut b = b.clone();
    b[0][k] += way;
    b[1][k] += way;
    b
}

fn rail(s: &Value, name: &str) -> Option<Box3> {
    array(&s["rail"]).iter().find(|r| text(&r[0]) == name).map(|r| box3(&r[2]))
}

/// What guides a slider at the worst end of its way: length still in the guide, length that is there to be guided, friction.
fn guided(s: &Value, q: &Value) -> (f64, f64, f64) {
    let k = s["k"].as_u64().unwrap() as usize;
    let way = floats(&q["way"]);
    let far = way.iter().map(|w| w.abs()).fold(0.0, f64::max);
    if let (Some(carriage), Some(on)) = (rail(s, "carriage"), rail(s, "rail")) {
        // carriage on a small rail that moves with the slider
        let least = way.iter().map(|w| overlap(&moved(&on, k, *w), &carriage, k)).fold(f64::INFINITY, f64::min);
        return (least, carriage[1][k] - carriage[0][k], ROLLING);
    }
    let body = box3(&q["body"]);
    if text(&q["kind"]) == "side" {
        let least = way.iter().map(|w| guide_length(s, &moved(&body, k, *w), *w, q)).fold(f64::INFINITY, f64::min);
        return (least, body[1][k] - body[0][k], FRICTION);
    }
    // the slider hangs on pins that slide in one or two bushes. At the end of the way the pins still reach (pins - way) deep
    let Some(pins) = q["pins"].as_f64() else {
        // plan of an older design: one bush, pins as long as the housing allows
        let b = box3(&s["box"]);
        let deep = (b[1][k] - b[0][k] - HOUSING_LOSS).max(1.0);
        return ((deep - far).clamp(0.0, BUSH), deep.min(BUSH), FRICTION);
    };
    let left = pins - far;
    let bushes: Vec<Vec<f64>> = array(&q["bushes"]).iter().map(floats).collect();
    let held: f64 = bushes.iter().filter(|b| left > b[0]).map(|b| b[1].min(left) - b[0]).sum();
    let end = bushes.iter().filter(|b| left > b[0]).map(|b| b[1].min(left)).fold(0.0, f64::max);
    let whole = bushes[bushes.len() - 1][1] - bushes[0][0];
    (if held > 0.0 { end - bushes[0][0] } else { 0.0 }, whole, FRICTION)
}

/// Length of a flat slider inside the housing, or of its lug inside the longer nose of the housing, whichever holds it further apart.
fn guide_length(s: &Value, body: &Box3, way: f64, q: &Value) -> f64 {
    let k = s["k"].as_u64().unwrap() as usize;
    let house = box3(&s["box"]);
    let inside = overlap(body, &house, k);
    if array(&s["nose"]).is_empty() {
        return inside;
    }
    let nose = box3(&s["nose"]);
    let lug = moved(&box3(array(&q["lug"]).last().unwrap()), k, way);
    if overlap(&lug, &nose, k) <= 0.0 {
        return inside;
    }
    let both: Vec<&Box3> = [&house, &nose].into_iter().filter(|g| overlap(&lug, g, k) > 0.0).collect();
    let lo = both.iter().map(|g| lug[0][k].max(g[0][k])).fold(f64::INFINITY, f64::min);
    let hi = both.iter().map(|g| lug[1][k].min(g[1][k])).fold(f64::NEG_INFINITY, f64::max);
    hi - lo
}

/// Share of a slider that is still inside its guide at the worst end of the stroke.
fn engagement(d: &Design) -> Finding {
    let plan = d.json("Slides/plan.json");
    let (mut out, mut plain, mut rails) = (vec![], Worst::least(), Worst::least());
    for s in array(&plan) {
        for q in array(&s["sliders"]).iter().filter(|q| text(&q["kind"]) != "direct") {
            // direct: the actuator moves something that has its own guide
            let (on, whole, _) = guided(s, q);
            let (share, on_rail) = (on / whole, !array(&s["rail"]).is_empty());
            // the balls of a small carriage must all stay on the rail
            if share < if on_rail { 0.999 } else { 0.35 } {
                out.push(text(&s["name"]).to_string());
            }
            if on_rail { &mut rails } else { &mut plain }.see(share, text(&s["name"]));
        }
    }
    let more = rails.value().map_or(String::new(), |v| {
        format!(". Carriages on a rail must stay on it with their whole length, smallest share {v:.2}")
    });
    let q = "Slides with less than 35 % of their length left in the guide at the end of the stroke";
    none("tolerance.guide_engagement", q, "slides", &out, 4)
        .basis("geometry from Slides/plan.json")
        .note(format!("smallest share {:.2}{more}", plain.v))
}

/// A slide pushed beside its guide locks itself when 2 * friction * offset / guide length reaches 1. The guide length is the one left at the worst end of the way.
fn sticking(d: &Design) -> Finding {
    let plan = d.json("Slides/plan.json");
    let (mut bad, mut worst) = (vec![], Worst::most());
    for s in array(&plan) {
        let k = s["k"].as_u64().unwrap() as usize;
        for q in array(&s["sliders"]) {
            if array(&q["lug"]).is_empty() || text(&q["kind"]) == "direct" {
                continue;
            }
            let (on, _, friction) = guided(s, q);
            let mid = |b: &Box3, i: usize| (b[0][i] + b[1][i]) / 2.0;
            let body = rail(s, "rail").unwrap_or_else(|| box3(&q["body"]));
            let lug = box3(&q["lug"][0]);
            let away = (0..3).filter(|i| *i != k).map(|i| (mid(&body, i) - mid(&lug, i)).powi(2)).sum::<f64>().sqrt();
            let v = 2.0 * friction * away / on.max(0.1);
            worst.see(v, text(&s["name"]));
            if v > 0.7 {
                bad.push(text(&s["name"]).to_string());
            }
        }
    }
    none("tolerance.guide_sticking", "Slides pushed so far off centre that they may stick", "slides", &bad, 4)
        .basis("2·µ·e/L ≤ 0.7, µ 0.15 for sliding and 0.01 for a rail with balls")
        .note(format!("highest value {:.2} at {}", worst.v, worst.at))
}

/// The small gearheads: does the centring fit into its bore, and does the motor turn within the limit of the maker?
fn gearheads(d: &Design) -> Vec<Finding> {
    let mut wrong = vec![];
    let mut n = 0;
    for f in ["units", "feeds"] {
        for g in d.rows(&format!("Units/{f}_gearheads.csv")).iter() {
            n += 1;
            if g.f("bore_mm") != 25.0 || &g["fit"] != "H7" || g.f("deep_mm") < 2.0 {
                wrong.push(format!("{} {} {}", &g["axis"], &g["bore_mm"], &g["fit"]));
            }
        }
    }
    let parts = d.rows("Parts/mechanics.csv");
    let small = |a: &str| parts.iter().any(|r| r["part_number"].starts_with("EG17") && &r["axis"] == a);
    let (mut fast, mut axes) = (Worst::most(), 0);
    for a in d.rows("data/axes.csv").iter().filter(|a| small(&a["axis"])) {
        axes += 1;
        fast.see(a.f("motor_rpm"), &a["axis"]);
    }
    vec![
        none(
            "tolerance.gearhead_pilot",
            "Plates whose bore does not take the 25 mm centring of the gearhead",
            "plates",
            &wrong,
            99,
        )
        .basis("EG17-G5 drawing: 25 h7, 2 mm high")
        .note(format!("{n} plates. EG17-G10 and G20 are taken to have the same front")),
        most("motion.gearhead_speed", "Fastest motor in front of a small gearhead", fast.value(), "rpm", 2000.0)
            .worst(fast.at)
            .basis("EG17-G5 drawing: 2,000 rpm at most, 1,000 rpm all the time")
            .note(format!("{axes} axes. All moves are short")),
    ]
}

/// Result of trying every screw, shaft and motor in the finished solids (design/src/motorend.py --check). A drive without a result counts as wrong.
fn motor_ends(d: &Design) -> Finding {
    let tried: HashMap<(String, String), String> = (d.rows("Stages/motor_ends.csv").iter())
        .map(|r| ((r["axis"].into(), r["item"].into()), r["fault"].into()))
        .collect();
    let (mut bad, mut n) = (vec![], 0);
    for r in d.rows("data/stages.csv").iter() {
        let folded = r["arrangement"].contains("folded") && !r["part_number"].is_empty();
        if r["unit"].ends_with("screw") || folded {
            n += 1;
            if tried.get(&(r["axis"].into(), r["item"].into())).is_none_or(|f| !f.is_empty()) {
                bad.push(r["axis"].to_string());
            }
        }
    }
    bad.sort();
    none("tolerance.motor_ends", "Drives whose motor end cannot be bolted together", "drives", &bad, 4)
        .basis("tried in the solids, Stages/motor_ends.csv")
        .note(format!("{n} drives"))
}

/// What is wrong with the five steps of one pair of rails, or an empty text.
fn pair(list: &Rows, axis: &str, items: &[String]) -> String {
    let on_pair = |t: &str| items.iter().any(|i| i == t);
    let is_mine = |r: &Row| r["note"].contains(&format!("pair {axis}:")) && on_pair(&r["part"]) && on_pair(&r["onto"]);
    let mine: Vec<&Row> = list.iter().filter(|r| is_mine(r)).collect();
    let touches = |r: &Row, i: &str| {
        !is_mine(r) && ["part", "onto"].iter().any(|k| &r[*k] == i || r[*k].ends_with(&format!(" of {i}")))
    };
    if mine.iter().map(|r| &r["do"]).ne(STEPS) {
        return format!("{} of {} steps, or not in order", mine.len(), STEPS.len());
    }
    let last = (list.iter().filter(|r| items.iter().any(|i| touches(r, i)))).map(|r| r.f("step")).fold(0.0, f64::max);
    if mine[0].f("step") < last {
        return "steps come before the last screw of a rail".into();
    }
    let second = &mine[0]["part"];
    let tight = |r: &&Row| &r["do"] == "screw on" && touches(r, second) && !r["note"].contains("finger tight");
    match list.iter().find(tight) {
        Some(r) => format!("{second} is tightened in step {}, before the travel has run", &r["step"]),
        None => String::new(),
    }
}

/// Every axis on two rails needs five steps in the assembly list, in this order, after the last screw of either rail. The second rail may not be tight before them.
fn rail_pairs(d: &Design) -> Finding {
    let id = "tolerance.rail_pairs";
    let mut pairs: BTreeMap<(String, String, bool), Vec<String>> = BTreeMap::new();
    for r in d.rows("Stages/moments.csv").iter().filter(|r| &r["rails_sharing"] == "2") {
        let k = (r["machine"].into(), r["axis"].into(), r["item"].ends_with(" second stage"));
        pairs.entry(k).or_default().push(r["item"].into());
    }
    if pairs.is_empty() {
        return missing(id, "Axes on two rails", "Stages/moments.csv", "No pair in the table.");
    }
    let mut bad = vec![];
    for ((machine, axis, _), items) in &pairs {
        let why = pair(&d.rows(&format!("Machines/{machine}/brackets.csv")), axis, items);
        if !why.is_empty() {
            bad.push(format!("{axis}: {why}"));
        }
    }
    let prices = d.rows("inputs/prices.csv");
    match prices.iter().find(|r| re("(?i)shim foil").is_match(&r["match"])) {
        Some(r) if r.f("quantity") >= 1.0 => {
            if !re(&format!(r"\b{}\b", FOIL.replace('.', r"\."))).is_match(&r["match"]) {
                bad.push(format!("no foil of {FOIL} mm on the buying list"));
            }
        }
        _ => bad.push("no shim foil on the buying list".into()),
    }
    none(id, "Rail pairs that nobody is told how to set parallel", "axes", &bad, 1)
        .basis("five steps in Machines/*/brackets.csv: fix one, run, tighten the other, shim, glue")
        .note(format!("{} pairs. Holes allow {PLAY} mm, the rails 0.004 to 0.010 mm (HIWIN MG series). Whether each pair runs free is measured when it is built", pairs.len()))
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = vec![engagement(d), sticking(d), rail_pairs(d), motor_ends(d)];
    out.extend(gearheads(d));
    out.extend([
        missing(
            "tolerance.stack",
            "Sum of tolerances from bed to tool for each precise task",
            "root sum square per machine",
            "Only the drawing tolerances are known. Needed first for N08 placing, N16 printing and N07 crimping.",
        ),
        missing(
            "tolerance.camera_offset",
            "Offset between camera and tool on N08, N11 and N14",
            "teaching routine, trial T13",
            "The teaching routine works in the simulation: every tool ends within 0.05 mm with cameras tilted by one degree (Control/aims.py --test). Trial T13 on the real machines is left.",
        ),
    ]);
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_lug_in_the_nose_guides_over_the_whole_length() {
        let v = serde_json::json!({"k": 0, "box": [[0, 0, 0], [10, 1, 1]], "nose": [[20, 0, 0], [30, 1, 1]]});
        let q = serde_json::json!({"lug": [[[0, 0, 0], [30, 1, 1]]], "way": [0]});
        assert_eq!(guide_length(&v, &[vec![0.0, 0.0, 0.0], vec![5.0, 1.0, 1.0]], 0.0, &q), 30.0);
    }
}
