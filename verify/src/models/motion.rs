//! Motion: can every motor move its load, do the screws run quietly, do vertical loads stay up without power?

use std::collections::HashMap;
use std::f64::consts::PI;

use crate::judge::{Finding, Worst, least, most};
use crate::table::{Design, found, num};

pub const G: f64 = 9.81;
// Rated torque Nm, from the maker's data sheets as listed in design/src/drives.py
const MOTORS: [(&str, f64); 8] = [
    ("CS-42", 0.60),
    ("CS-42S", 0.56),
    ("CS-42P", 0.16),
    ("CS-57", 1.9),
    ("CS-57S", 1.9),
    ("CS-20H", 0.018),
    ("A6-100W", 0.32),
    ("A6-400W", 1.27),
];
const SCREW_EFFICIENCY: f64 = 0.85; // rolled ball screw, C7. Makers state 0.9 when new
const GUIDE_FRICTION: f64 = 0.01; // recirculating ball guide with seals

/// T = F · lead / (2π · efficiency). F is process force, weight on vertical axes and guide friction.
fn screw_torque(d: &Design) -> Finding {
    let mut worst = Worst::least();
    for x in d.rows("data/axes.csv").iter() {
        let lead = found(r"^ball screw (\d+) mm lead", &x["gearing"]);
        let rated = MOTORS.iter().find(|m| m.0 == &x["motor"]);
        let (Some(lead), Some((_, rated)), "servo") = (lead, rated, &x["type"]) else { continue };
        let weight = x.f("moved_kg") * G;
        let force = x.f("force_N") + if &x["dir"] == "z" { weight } else { weight * GUIDE_FRICTION };
        let gear = found(r"(\d+):1", &x["gearing"]).map_or(1.0, |r| num(&r) * 0.9);
        let torque = force * num(&lead) / 1000.0 / (2.0 * PI * SCREW_EFFICIENCY) / gear;
        let shared = if x["note"].contains("ganged") { x.f("motors").max(1.0) } else { 1.0 };
        worst.see(rated * shared / torque.max(1e-6), &x["axis"]);
    }
    least("motion.screw_torque", "Rated motor torque over the torque the screw needs", worst.value(), "x", 1.5)
        .worst(worst.at)
        .basis("T = F·lead/(2π·η), η 0.85")
        .note("Step motors lose torque with speed, so 1.5 is the least that makes sense. Trial T1 measures it.")
}

/// Force on the teeth of every pinion against the maker's rating of the tooth flank for continuous running, or of the tooth root if that is lower.
fn pinions(d: &Design) -> Finding {
    let rating: HashMap<String, f64> = (d.rows("inputs/pinions.csv").iter())
        .map(|r| {
            let nm = r.f("flank_Nm").min(r.f("bending_Nm"));
            (r["part_number"].into(), 2000.0 * nm / (r.f("module") * r.f("teeth")))
        })
        .collect();
    let axes = d.rows("data/axes.csv");
    let (mut worst, mut n, mut over) = (Worst::most(), 0, 0);
    for r in d.rows("Parts/mechanics.csv").iter() {
        if !["pinion", "rack and pinion"].contains(&&r["role"]) {
            continue;
        }
        let x = axes.iter().find(|x| x["axis"] == r["axis"]).expect("axis of a pinion");
        let weight = x.f("moved_kg") * G;
        let share = if &x["dir"] == "z" { 1.0 } else { 0.15 };
        let must = (x.f("force_N") + weight * share) / x.f("motors").max(1.0);
        let push = must.max(r.f("load")); // the parts list must not claim less than the weight and the process need
        let part = if &r["role"] == "rack and pinion" { "CCLU-C2-E-2.0-25-B20-B-P20" } else { &r["part_number"] };
        let load = rating.get(part).filter(|v| **v > 0.0).map_or(9.9, |v| push / v);
        n += 1;
        over += (load > 1.0) as i32;
        worst.see(load, &r["axis"]);
    }
    most(
        "motion.pinion_load",
        "Force on a pinion over the force its teeth take for continuous running",
        worst.value(),
        "x",
        1.0,
    )
    .worst(worst.at)
    .basis("maker's flank and bending ratings in design/inputs/pinions.csv")
    .note(format!("{n} pinions, {over} above their rating"))
}

/// Critical speed of a screw: n = f · d / L² · 1e7 (1/min, mm). f = 15.1 for one end fixed and one end supported.
fn whip(d: &Design) -> Vec<Finding> {
    let axes = d.rows("data/axes.csv");
    let (mut worst, mut dn) = (Worst::most(), Worst::most());
    for s in d.rows("data/stages.csv").iter() {
        let speed = axes.iter().find(|x| x["axis"] == s["axis"]).map_or(0.0, |x| x.f("motor_rpm"));
        let rpm = if speed != 0.0 { speed } else { s.f("rpm") };
        let Some(size) = found(r"^(\d+) x \d+$", &s["line"]).map(|v| num(&v)) else { continue };
        if rpm == 0.0 {
            continue;
        }
        let free = s.f("rail_mm").max(1.0);
        worst.see(rpm / (15.1 * size * 0.85 / (free * free) * 1e7), &s["axis"]);
        dn.see(size * rpm, &s["axis"]);
    }
    vec![
        most("motion.screw_whip", "Screw speed as a share of its critical speed", worst.value(), "", 0.8)
            .worst(worst.at)
            .basis("n = 15.1·d/L²·10⁷, 80 % rule of the screw makers"),
        most("motion.screw_dn", "Diameter times speed of the ball screws", dn.value(), "mm/min", 70000.0)
            .worst(dn.at)
            .basis("DN limit 70,000 for rolled miniature screws"),
    ]
}

/// Every vertical axis with a load needs a brake or a drive that cannot be pushed back.
fn hold_up(d: &Design) -> Finding {
    let (mut open, mut n) = (vec![], 0);
    for x in d.rows("data/axes.csv").iter() {
        let kg = x.f("moved_kg");
        if &x["dir"] != "z" || kg <= 0.0 || ["passive", "hand"].contains(&&x["type"]) {
            continue;
        }
        n += 1;
        // below 5 N it is too light to hurt or to fall against its own friction
        let holds = ["brake", "self-locking"].contains(&&x["brake"]);
        if kg * G >= 5.0 && !holds && !["micro", "solenoid", "vendor"].contains(&&x["type"]) {
            open.push(x["axis"].to_string());
        }
    }
    let first = open.iter().take(6).cloned().collect::<Vec<_>>().join(" ");
    most("motion.vertical_brake", "Vertical axes without a brake", open.len() as f64, "axes", 0.0)
        .worst(if open.is_empty() { format!("0 of {n}") } else { first })
        .basis("IEC 60204-1, ISO 13849-2: gravity load must be held without power")
}

fn brakes(d: &Design) -> Finding {
    let mut worst = Worst::least();
    for s in d.rows("Electrical/stopping.csv").iter() {
        let need = s.f("brake_torque_needed_Nm");
        if need > 0.0 && &s["brake"] == "yes" {
            worst.see(s.f("motor_brake_Nm") / need, &s["axis"]);
        }
    }
    least("motion.brake_margin", "Brake torque over the torque of twice the hanging load", worst.value(), "x", 1.0)
        .worst(worst.at)
        .basis("stopping.csv already doubles the load")
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = vec![screw_torque(d), pinions(d)];
    out.extend(whip(d));
    out.extend([hold_up(d), brakes(d)]);
    out
}
