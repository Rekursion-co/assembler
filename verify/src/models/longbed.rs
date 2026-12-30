//! The clamps on the bed of the long mill (finding F172): does every clamp stand on a strip, on a thread, on its blank and out of the way of
//! the tools, do blocks and fingers hold, and does no plate buckle between them? The plan is made by design/LongMill/src/plan.py.
//!
//! Places: x across the bed from the left side of the first blank, y along it from where blanks may begin, all in mm.

use std::collections::{BTreeMap, HashMap};
use std::f64::consts::PI;

use super::pallet::{loaded_of, misplaced};
use crate::judge::{Finding, Worst, least, none};
use crate::table::{Design, Row, num, numbers};

const FOLDER: &str = "LongMill";

fn size(d: &Design, name: &str) -> f64 {
    let rows = d.rows("LongMill/inputs/bed.csv");
    rows.iter().find(|r| &r["name"] == name).unwrap_or_else(|| panic!("no size {name}")).f("value")
}

fn process(d: &Design, name: &str) -> f64 {
    let rows = d.rows("LongMill/inputs/process.csv");
    rows.iter().find(|r| &r["name"] == name).unwrap_or_else(|| panic!("no value {name}")).f("value")
}

/// Stretches of a long side, "from:to from:to".
fn spans(text: &str) -> Vec<(f64, f64)> {
    text.split_whitespace().map(|q| numbers(q, &[':'])).map(|v| (v[0], v[1])).collect()
}

/// How far the clamps of a strip press to both sides of its middle, and how wide they are there.
fn half(d: &Design, held: &str) -> (f64, f64) {
    let s = |n: &str| size(d, n);
    if held == "block" {
        (s("jaw_at") + s("jaw_wide") / 2.0, s("block_wide") / 2.0)
    } else {
        (s("finger_wide") / 2.0, s("finger_wide") / 2.0)
    }
}

/// Does a tool come where a block or a finger stands? `turned`: the blank lies the other way round.
fn in_the_way(d: &Design, r: &Row, near: &Row, middles: &[f64], turned: bool) -> bool {
    let (held, long) = (&r["held"], r.f("long"));
    let wide = half(d, held).1;
    let mut looks = vec![(if held == "block" { "below" } else { "top" }, wide)];
    if held != "block" {
        // a finger stands beside the plate as wide as its strip, but its two corners there are cut back
        let s = |n: &str| size(d, n);
        looks.push(("below", s("strip_wide") / 2.0 - s("finger_step") + s("finger_free") - 0.01));
    }
    looks.iter().any(|(kind, wide)| {
        ["left", "right"].iter().any(|side| {
            spans(&near[format!("{kind}_{side}").as_str()]).iter().any(|&(a, b)| {
                let (a, b) = if turned { (long - b, long - a) } else { (a, b) };
                middles.iter().any(|u| a < u + wide && b > u - wide)
            })
        })
    })
}

/// How far below its nose the spindle has to come for one side of a blank, over what it can: more than 0 means that a cutter hangs in the air.
/// `under`: the underside of the blank over the low strips.
fn hangs(d: &Design, tools: &HashMap<String, (f64, f64)>, work: &Row, high: f64, under: f64) -> f64 {
    let low = |id: &str| {
        let (out, reach) = tools[id];
        process(d, "nose_low") - under - 30.0 - out - (high - reach).max(-process(d, "through"))
    };
    let all = work["cutters"].split_whitespace().map(|q| q.split(':').next().unwrap());
    all.filter(|q| tools.contains_key(*q)).map(low).fold(0.0, f64::max)
}

fn places(d: &Design) -> Finding {
    let s = |n: &str| size(d, n);
    let whole = |v: f64| (v - v.round()).abs() < 1e-6;
    let near = d.rows("LongMill/data/near_sides.csv");
    let near: HashMap<&str, &Row> = near.iter().map(|r| (&r["program"], r)).collect();
    let pallets = loaded_of(d, FOLDER, "near_sides");
    let (mut bad, mut count) = misplaced(d, &pallets);
    let rows = d.rows("LongMill/data/bed_clamps.csv");
    let mut by: BTreeMap<String, Vec<&Row>> = BTreeMap::new();
    for r in rows.iter() {
        by.entry(r["load"].to_string()).or_default().push(r);
    }
    let work = d.rows("LongMill/data/work.csv");
    let work: HashMap<&str, &Row> = work.iter().map(|r| (&r["program"], r)).collect();
    let tools: HashMap<String, (f64, f64)> = ["Mill", FOLDER]
        .iter()
        .flat_map(|f| d.rows(&format!("{f}/inputs/cutters.csv")).iter().cloned().collect::<Vec<Row>>())
        .map(|r| (r["id"].to_string(), (r.f("out"), r.f("reach"))))
        .collect();
    let mut seen: HashMap<String, usize> = HashMap::new();
    for load in d.rows("LongMill/data/loads_of_the_bed.csv").iter() {
        let (name, stands) = (format!("load {}", &load["load"]), &load["stands"]);
        if stands == "pit" {
            continue;
        }
        let mine = by.remove(&load["load"] as &str).unwrap_or_default();
        // every blank of this load, and where the table of the clamps has it
        let mut open: Vec<(String, Vec<f64>)> = (load["programs"].split('|'))
            .map(|q| q.split_once('@').expect("a place"))
            .map(|(n, at)| (n.to_string(), numbers(at, &[','])))
            .collect();
        let mut take = |n: &str, x: f64, y: f64| {
            let at = open.iter().position(|(m, at)| m == n && (at[0] - x).abs() < 0.11 && (at[1] - y).abs() < 0.11);
            at.map(|i| open.remove(i)).is_some()
        };
        let first = s(if stands == "end" { "first_end" } else { "first" });
        let mut under = vec![];
        for r in &mine {
            let what = &r["what"];
            let mut say = |text: &str| bad.push(format!("{name}: {what} {text}"));
            let (x, y, wide, long) = (r.f("x"), r.f("y"), r.f("wide"), r.f("long"));
            *seen.entry(what.to_string()).or_default() += 1;
            if let Some(p) = pallets.iter().find(|p| p.name == what) {
                // a pallet lies with its front stop to the right
                if !p.blanks.iter().all(|q| take(&q.name, x + wide - q.v - q.b, y + q.u)) {
                    say("has blanks that the load does not know");
                }
            } else if !take(what, x, y) {
                say("does not stand there in the load");
            }
            if !whole(x / s("raster")) || x < 0.0 || x + wide > process(d, "width_holes") + 0.1 {
                say("begins behind no groove");
            }
            let up = r.f("up");
            if (up != 0.0 && up != s("riser_high")) || up != load.f("up") || (stands == "end" && up == 0.0) {
                say("stands on other strips than its load");
            }
            if &r["held"] == "vice" {
                let q = work[what];
                let (a, b) = (q.f("x").max(q.f("y")), q.f("x").min(q.f("y")));
                if a > process(d, "vice_long") || b > 125.0 || q.f("z") - 1.0 < process(d, "vice_least") {
                    say("does not fit into a vice");
                }
                continue;
            }
            if stands == "bed" {
                // does the spindle come down to it with every cutter, and past its right side?
                let one = [(what.to_string(), r.f("high"), up)];
                let on_pallet = pallets.iter().find(|p| p.name == what);
                let all = on_pallet.map(|p| p.blanks.iter().map(|q| (q.name.clone(), q.high, up + 25.0)).collect());
                for (name, high, under) in all.unwrap_or(one.to_vec()) {
                    if work.get(name.as_str()).is_some_and(|w| hangs(d, &tools, w, high, under) > 0.01) {
                        say("is too low for a short cutter");
                    }
                }
                let outline = work.get(what as &str).is_some_and(|w| &w["kind"] == "outline");
                if on_pallet.is_some() || outline {
                    if x + wide > process(d, "width") + 4.0 {
                        say("is too wide for a cutter beside it");
                    }
                } else if x + wide > process(d, "spindle_right")
                    && near.get(what as &str).is_some_and(|n| !n["top_right"].is_empty())
                {
                    say("has a hole further right than the spindle");
                }
            }
            let on = numbers(&r["strips"], &[' ']);
            let (press, _) = half(d, &r["held"]);
            for c in &on {
                let i = (c - first) / s("strip_each");
                if !whole(i) || i < 0.0 || i >= s("strips") {
                    say("is clamped where no strip lies");
                }
                if c - y - press < 0.9 || c - y + press > long - 0.9 {
                    say("has a clamp beside it");
                }
                under.push(c.round() as i64);
            }
            count += on.len() * 2;
            let slim = long < s("strip_each") + 2.0 * press + 2.0;
            let least = if slim { 1.0 } else { (1.0 + (long / s("span")).floor()).max(2.0) };
            if (on.len() as f64) < least {
                say("has too few clamps");
            }
            let middles: Vec<f64> = on.iter().map(|c| c - y).collect();
            if let Some(n) = near.get(what) {
                // a bar longer than the bed is turned end for end for its other half
                let twice = long > process(d, "length_holes");
                if in_the_way(d, r, n, &middles, false) && (!twice || in_the_way(d, r, n, &middles, true)) {
                    say("has a clamp where a tool passes");
                }
                // a tool that comes low at an end must not meet a block that stands out past it
                let (short, out) = (&n["short"], half(d, &r["held"]).1);
                let meets = !short.is_empty() && num(short) < s("block_high") - s("board") + s("clear");
                if &r["held"] == "block" && meets && middles.iter().any(|u| u - out < 0.0 || u + out > long) {
                    say("has a block that stands out past an end where a tool comes low");
                }
            } else if stands == "bed" && !what.starts_with("pallet ") {
                say("has no row in near_sides.csv");
            }
        }
        if mine.iter().filter(|r| &r["held"] == "vice").count() as f64 > process(d, "vices") {
            bad.push(format!("{name}: not enough vices"));
        }
        for (i, a) in mine.iter().enumerate() {
            for b in &mine[i + 1..] {
                let (l, r) = if a.f("x") <= b.f("x") { (a, b) } else { (b, a) };
                let beside = a.f("y") < b.f("y") + b.f("long") && b.f("y") < a.f("y") + a.f("long");
                let room = if &a["held"] == "block" && &b["held"] == "block" {
                    s("play") + s("block_deep")
                } else {
                    2.0 * s("finger_out")
                };
                if beside && r.f("x") - l.f("x") - l.f("wide") < room - 1e-6 {
                    bad.push(format!("{name}: no room for a clamp between {} and {}", &l["what"], &r["what"]));
                }
            }
        }
        under.sort_unstable();
        under.dedup();
        // a load of thin blanks has them on the whole bed, so that nobody counts strips
        let raised = if load.f("up") == 0.0 {
            0.0
        } else if stands == "end" {
            under.len() as f64
        } else {
            s("strips")
        };
        if raised > s("riser_strips") {
            bad.push(format!("{name}: {raised} strips need a second one"));
        }
        for held in ["block", "finger"] {
            // between two blanks one block is enough, a finger presses on both sides of each blank
            let need = |r: &&&Row| {
                numbers(&r["strips"], &[' ']).len() as f64 * if held == "block" && r.f("x") > 0.0 { 1.0 } else { 2.0 }
            };
            let need: f64 = mine.iter().filter(|r| &r["held"] == held).map(|r| need(&r)).sum();
            if need > s(&format!("{held}s")) {
                bad.push(format!("{name}: {need} {held}s, more than the workshop has"));
            }
        }
        bad.extend(open.iter().map(|(n, _)| format!("{name}: no clamp for {n}")));
    }
    bad.extend(by.keys().map(|k| format!("load {k} of the clamps does not exist")));
    let unlike = pallets.iter().filter(|p| seen.get(&p.name).copied() != Some(1));
    bad.extend(unlike.map(|p| format!("{} is not on the bed once", p.name)));
    none("long_milling.clamp_places", "Clamps on the bed and on its pallets that find no place", "faults", &bad, 4)
        .basis(format!(
            "{count} clamps of data/bed_clamps.csv and data/clamps.csv, and the vices: strip, groove, way of the jaw, blank, neighbours, and no tool there (data/near_sides.csv)"
        ))
        .note("Tall bases in the pit are not in it. Plan and check have the same author. Trial P16 pulls on clamped blanks")
}

/// What holds each blank of the plan against the cutters: (force of all its clamps in N, way from the stop to the clamps in mm).
pub fn grips(d: &Design) -> HashMap<String, Vec<(f64, f64)>> {
    let force = process(d, "clamp_N");
    let mut out: HashMap<String, Vec<(f64, f64)>> = HashMap::new();
    for q in loaded_of(d, FOLDER, "near_sides").into_iter().flat_map(|l| l.blanks) {
        out.entry(q.name).or_default().push((force * q.clamps.len() as f64, q.b));
    }
    for r in d.rows("LongMill/data/bed_clamps.csv").iter().filter(|r| &r["held"] == "block") {
        let n = r["strips"].split_whitespace().count() as f64;
        out.entry(r["what"].to_string()).or_default().push((2.0 * force * n, r.f("wide")));
    }
    out
}

fn bears(d: &Design) -> Finding {
    let work = d.rows("LongMill/data/work.csv");
    let metal: HashMap<&str, &str> = work.iter().map(|r| (&r["program"], &r["metal"])).collect();
    let mut low = Worst::least();
    for r in d.rows("LongMill/data/bed_clamps.csv").iter().filter(|r| &r["held"] == "block") {
        let Some(m) = r["what"].split('+').next().and_then(|n| metal.get(n)) else { continue };
        let spring = if *m == "steel" { 210e3 } else { 69e3 };
        let press = 2.0 * process(d, "clamp_N") * r["strips"].split_whitespace().count() as f64;
        let (a, b, h) = (r.f("long"), r.f("wide"), r.f("high"));
        low.see(
            PI * PI * spring * a * h.powi(3) / (12.0 * 0.91 * b * b) / press,
            format!("{}, {a} x {b} x {h} mm", &r["what"]),
        );
    }
    least(
        "long_milling.clamp_bears",
        "What a plate bears from the side before it buckles, over the push of its clamps",
        low.value(),
        "x",
        1.48,
    )
    .worst(low.at)
    .basis("Euler, both long sides free to turn. Thinner plates that only get holes lie under fingers")
}

fn strength(d: &Design) -> Finding {
    let s = |n: &str| size(d, n);
    let p = |n: &str| super::pallet::size(d, n);
    let (force, screw) = (process(d, "clamp_N"), s("screw_N"));
    let push = 2.0 * force; // two jaws of one block
    let ribs = (s("block_deep") / s("raster")).floor();
    let mut low = Worst::least();
    // all of the push through the ribs, friction does not count. The holes of both screws take a piece out of each rib
    // and so does the head of a screw of a second strip, if a block stands over it
    let line = push / (ribs * (s("block_wide") - 2.0 * 5.4 - 9.2));
    let (land, touch) = (s("raster") - s("groove_wide"), s("rib_high") - 0.2);
    let bend = line * (s("groove_deep") - touch / 2.0) / (land * land / 6.0);
    let shear = line / land;
    low.see(240.0 / (bend * bend + 3.0 * shear * shear).sqrt(), "land between two grooves");
    low.see(240.0 / (line / touch), "sides of the grooves");
    let thread = |dia: f64, long: f64, shear: f64| PI * dia * long * 0.875 * shear;
    low.see(
        thread(5.0, p("thread_mm").min(20.0 - (s("block_high") - 5.3)), 0.6 * 295.0) / screw,
        "thread M5 in the strip",
    );
    let left = s("flat_screw") + p("jaw_deep") - p("dog_mm") - s("stroke") - p("pocket_deep");
    low.see(thread(6.0, left, 0.6 * 700.0) / force, format!("thread M6 of a jaw, {left:.1} mm of it left"));
    low.see(
        2.0 * screw * s("block_deep") / 2.0 / (push * p("screw_axis")),
        "both screws of a block that nothing backs",
    );
    // a finger: its screw sits half way between lip and heel
    let arm = (s("finger_out") + s("finger_lip")) / 2.0 - s("finger_lip") / 2.0;
    let section = (s("finger_wide") - 5.5) * s("finger_high").powi(2) / 6.0;
    low.see(490.0 / (s("finger_N") * arm / section), "a finger, bent over its heel");
    low.see(screw / (2.0 * s("finger_N")), "screw of a finger");
    least("long_milling.clamp_strength", "Strength of blocks, fingers, grooves and threads of the bed over the force of the clamps", low.value(), "x", 1.0)
        .worst(low.at)
        .basis(format!("{force:.0} N for a jaw, {screw:.0} N for a screw M5, which could bear {:.0} N. Strip EN AW-6082 T651, blocks and fingers of C45, tempered", 1100.0 * 14.2 / 1.25))
        .note("By hand, without a torque key, a person can pull harder")
}

pub fn run(d: &Design) -> Vec<Finding> {
    vec![places(d), bears(d), strength(d)]
}
