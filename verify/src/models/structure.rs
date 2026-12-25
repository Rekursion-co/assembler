//! Structure: do screws hold by friction, do brackets and shelves stay stiff, does the frame shake?

use std::collections::{BTreeMap, HashMap, HashSet};

use crate::judge::{Finding, Worst, least, most, none};
use crate::table::{Design, Row, array, axis, floats, re, text};

const FRICTION: f64 = 0.15; // dry aluminium or painted steel, lower bound

/// Clamp force times friction against the design load. Below 1 the joint slips and leans on its screws.
fn friction_joints(d: &Design) -> Finding {
    let (mut slip, mut n, mut worst) = (0, 0, Worst::least());
    for (machine, f) in d.of_machines(r"^joints\.csv$") {
        for j in d.rows(&f).iter().filter(|j| &j["type"] == "screw" && j.f("static_N") != 0.0) {
            let margin = j.f("clamp_N") * j.f("n") * FRICTION / j.f("static_N");
            n += 1;
            slip += (margin < 1.0) as i32;
            worst.see(margin, format!("{machine} {}", &j["key"]));
        }
    }
    let seen = (n > 0).then_some(slip as f64);
    most("structure.joint_friction", "Screwed joints that slip under their static load", seen, "joints", 0.0)
        .worst(format!("{}, {:.2} x", worst.at, worst.v))
        .basis("VDI 2230: F ≤ n·clamp·µ, µ 0.15")
        .note(format!("{n} joints"))
}

fn screw_safety(d: &Design) -> Finding {
    let mut worst = Worst::least();
    let mut files: Vec<String> = d.of_machines(r"^joints\.csv$").into_iter().map(|f| f.1).collect();
    files.push("Frame/joints.csv".into());
    for f in files {
        for j in d.rows(&f).iter().filter(|j| &j["type"] == "screw" && j.f("SF") != 0.0) {
            worst.see(j.f("SF"), &j["key"]);
        }
    }
    least("structure.screw_safety", "Lowest screw safety factor in the joint tables", worst.value(), "x", 2.0)
        .worst(worst.at)
        .basis("read from joints.csv, not recalculated")
}

fn brackets(d: &Design) -> Finding {
    let mut w = Worst::most();
    d.rows("Stages/adapters.csv").iter().for_each(|r| w.see(r.f("bend_mm"), &r["no"]));
    most("structure.bracket_bend", "Largest bend of a drive bracket", w.value(), "mm", 0.1)
        .worst(w.at)
        .basis("read from Stages/adapters.csv")
}

fn shelves(d: &Design) -> Finding {
    let mut w = Worst::least();
    for r in d.rows("Frame/light.csv").iter().filter(|r| r["safety"].parse::<f64>().is_ok()) {
        w.see(r.f("safety"), format!("part {} {}", &r["no"], &r["name"]));
    }
    least("structure.light_frame", "Lowest safety factor of the light frame parts", w.value(), "x", 2.0)
        .worst(w.at)
        .basis("beam bending, read from Frame/light.csv")
}

/// Faces of the welded parts that can move further than the metal to spare on them, and parts that are drilled before the welding.
/// The movement is worked out here from the study's boxes: 1 mm of length and 20 minutes of tilt over the arm from the seam (ISO 13920, class A).
fn weld_distortion(d: &Design) -> Finding {
    type Key = (String, String);
    let group = |path: &str| {
        let mut out: BTreeMap<Key, Vec<Row>> = BTreeMap::new();
        for r in d.rows(path).iter() {
            out.entry((r["machine"].into(), r["part"].into())).or_default().push(r.clone());
        }
        out
    };
    let welded = group("data/welds.csv");
    let (route, faces) = (group("Parts/weld_route.csv"), group("data/weldments.csv"));
    let source = d.json("data/source.json");
    let (mut bad, mut n) = (vec![], 0);
    for (k, seams) in &welded {
        let steps = |f: &dyn Fn(&Row) -> bool| -> Vec<i64> {
            route.get(k).map_or(vec![], |steps| steps.iter().filter(|r| f(r)).map(|r| r.f("step") as i64).collect())
        };
        let rest = steps(&|r| &r["station"] == "REST");
        let weld = steps(&|r| &r["station"] == "WELD");
        let made = steps(&|r| re(r"\d+ holes").is_match(&r["what"]));
        let none = vec![];
        let faces = faces.get(k).unwrap_or(&none);
        let order = match (weld.iter().max(), rest.iter().min(), made.iter().min()) {
            (Some(w), Some(r), Some(m)) => w <= r && m >= r,
            _ => false,
        };
        if !order || faces.iter().filter(|f| &f["datum"] == "1").count() != 1 {
            bad.push(format!("{} {}", k.0, k.1));
        }
        let parts = array(&source[&k.0]["parts"]);
        let piece = |id: &str| {
            let p = parts.iter().find(|p| text(&p["id"]) == id).expect("piece of a welded part");
            (floats(&p["centre"]), floats(&p["size"]))
        };
        for f in faces.iter().filter(|f| &f["way"] == "mill" && &f["datum"] != "1") {
            n += 1;
            let a = axis(&f["axis"]);
            let (pc, ps) = piece(&f["piece"]);
            let mut arm = f64::INFINITY;
            for s in seams.iter().filter(|s| s["id_a"] == f["piece"] || s["id_b"] == f["piece"]) {
                let (qc, qs) = piece(if f["piece"] == s["id_a"] { &s["id_b"] } else { &s["id_a"] });
                let gap = |i: usize| (pc[i] - qc[i]).abs() - (ps[i] + qs[i]) / 2.0;
                let w = (1..3).fold(0, |w, i| if gap(i) > gap(w) { i } else { w }); // the seam lies across this direction
                let across = |v: &[f64]| (0..3).filter(|i| *i != w).map(|i| v[i]).product::<f64>();
                arm = arm.min(if across(&ps) > across(&qs) {
                    0.0 // this one is the base of the other
                } else if w != a {
                    ps[w]
                } else {
                    (0..3).filter(|i| *i != a).map(|i| ps[i]).fold(0.0, f64::max) / 2.0
                });
            }
            let need = if arm > 0.0 { 1.0 + (20.0f64 / 60.0).to_radians().tan() * arm } else { 0.5 };
            if f.f("to_spare_mm") < need - 0.05 {
                bad.push(format!("{} {} {} at {}: {need:.1} mm", k.0, k.1, &f["axis"], &f["at"]));
            }
        }
    }
    none(
        "structure.weld_distortion",
        "Welded parts with holes before the welding, or a face that can move further than the metal left on it",
        "places",
        &bad,
        3,
    )
    .basis("ISO 13920 class A for the movement, to be compared with the first real part")
    .note(format!("{} parts, {n} faces beside the datum", welded.len()))
}

/// The frame sways at a few hertz. A machine carries tool and workpiece on one base plate, so the sway only matters through the sag of the machine itself:
/// movement between tool and workpiece = sag under gravity x shaking of the base / g. The tool side and the work side may both sag.
fn frame_modes(d: &Design) -> Finding {
    let modes: Vec<f64> =
        d.rows("data/frame_modes.csv").iter().filter(|r| &r["no"] == "1").map(|r| r.f("Hz")).collect();
    let axes = d.rows("data/axes.csv");
    let mut heavy: HashMap<&str, f64> = HashMap::new();
    for r in axes.iter().filter(|r| re(r"/[XY]").is_match(&r["axis"])) {
        let v = heavy.entry(&r["machine"]).or_default();
        *v = v.max(r.f("moved_kg"));
    }
    let sag = 2.0 * d.rows("Stages/adapters.csv").iter().map(|r| r.f("bend_mm")).fold(0.0, f64::max);
    let (mut seen, mut worst) = (HashSet::new(), Worst::most());
    let sway = d.rows("data/frame_sway.csv");
    for r in sway.iter() {
        let short = |n: &str| n.split('-').next().unwrap().to_string();
        let m = &r["machine"];
        seen.insert(if m.starts_with("N02") { "N02".into() } else { m.to_string() });
        let by = &r["shaken_by"];
        let kg = heavy.get(by).or_else(|| heavy.get(short(by).as_str())).copied().unwrap_or(0.0);
        let shake = r.f("per_N") * 0.5 * kg; // mm/s² at the 0.5 m/s² of every axis
        worst.see(sag * shake / 9810.0, format!("{m}, shaken by {by}, joints {}", &r["joints"]));
    }
    let machines = d.rows("data/machines.csv");
    let kg = |m: &str| machines.iter().find(|r| &r["module"] == m).map_or(0.0, |r| r.f("kg"));
    let lost = axes
        .iter()
        .map(|r| &r["machine"])
        .find(|m| !seen.contains(*m) && *m != "N01" && !m.starts_with("N02") && kg(m) != 0.0);
    let sure = lost.is_none() && modes.len() >= 3;
    most(
        "structure.frame_modes",
        "Movement between tool and workpiece while the shared frame sways",
        worst.value().filter(|_| sure),
        "mm",
        0.01,
    )
    .worst(lost.map_or(worst.at, |m| format!("not in data/frame_sway.csv: {m}")))
    .basis("beam model src/framemodes.py with soft, middle and stiff joints, damping 2 %; pushes from data/axes.csv, sag from Stages/adapters.csv")
    .note(format!(
        "The frame itself sways at {:.1} to {:.1} Hz, far below 15 Hz. The machines are decoupled: a fifth of the 0.05 mm tasks is allowed. The lift stands on the floor. Joint stiffness is assumed until the bump test on the real frame",
        modes.iter().copied().fold(f64::INFINITY, f64::min),
        modes.iter().copied().fold(0.0, f64::max)
    ))
}

pub fn run(d: &Design) -> Vec<Finding> {
    vec![friction_joints(d), screw_safety(d), brackets(d), shelves(d), frame_modes(d), weld_distortion(d)]
}
