//! Safety: is every known hazard answered, do safety functions reach their level, are the parts for them bought?
//!
//! These models find gaps. They never show that a machine is safe. Only a competent person can sign that.

use std::collections::{BTreeSet, HashMap, HashSet};

use crate::judge::{Finding, Worst, least, missing, most, none};
use crate::table::{Design, Row, Rows, found, num, re};

fn filled(r: &Row, need: &[&str]) -> bool {
    need.iter().all(|k| r.has(k) && !r[*k].trim().is_empty())
}

fn hazards(d: &Design) -> Vec<Finding> {
    let h = d.rows("Papers/hazards.csv");
    let need = ["measure", "left_over", "risk_left", "proof", "evidence"];
    let mut bare: Vec<String> = h.iter().filter(|r| !filled(r, &need)).map(|r| r["no"].into()).collect();
    let lost = |r: &&Row| r["evidence"].split(' ').any(|e| !d.path(e).exists());
    bare.extend(h.iter().filter(lost).map(|r| r["no"].into()));
    let unsigned = h.iter().filter(|r| r["checked_by"].trim().is_empty()).count();
    let q = "Hazards without measure, remaining risk, proof or an existing file as evidence";
    vec![
        none("safety.hazard_measures", q, "hazards", &bare, 8)
            .basis("ISO 12100")
            .note(format!("{} hazards listed", h.len())),
        most("safety.hazard_signed", "Hazards nobody has checked and signed", unsigned as f64, "hazards", 0.0)
            .basis("ISO 12100, competent person")
            .note("Fails on purpose until a person has signed."),
    ]
}

fn functions(d: &Design) -> Finding {
    let mut worst = Worst::most();
    for r in d.rows("Electrical/safety.csv").iter() {
        let allowed = num(r["needed"].split("below").nth(1).expect("a level names its limit"));
        worst.see(r.f("failures_per_hour") / allowed, &r["function"]);
    }
    let q = "Rate of dangerous failures of a safety function over what its level allows";
    most("safety.function_level", q, worst.value(), "", 1.0)
        .worst(worst.at)
        .basis("ISO 13849-1, PL c and PL d")
        .note("Calculated from published figures. Not certified.")
}

/// The door lock must hold longer than the longest stop.
fn lock(d: &Design) -> Finding {
    let h = d.rows("Papers/hazards.csv");
    let seconds = (h.iter())
        .flat_map(|r| re(r"open for (\d+) s").captures_iter(&r["measure"]).map(|c| num(&c[1])).collect::<Vec<_>>())
        .fold(f64::INFINITY, f64::min);
    let seconds = if seconds.is_finite() { seconds } else { 0.0 };
    let mut stop = Worst::most();
    d.rows("Electrical/stopping.csv").iter().for_each(|r| stop.see(r.f("stop_s"), &r["axis"]));
    let share = stop.value().map(|s| seconds / s);
    least("safety.door_lock_time", "Time the door stays locked over the longest stop", share, "x", 1.5)
        .worst(format!("{}, {} s", stop.at, stop.v))
        .basis("ISO 14119")
}

fn parts(d: &Design) -> Finding {
    let bill = d.bill();
    let need = [
        ("safety controller", "safety controller"),
        ("emergency stop", "emergency stop"),
        ("door switch", "door switch"),
        ("horn", "horn"),
        ("signal lamp", "signal lamp"),
        ("smoke alarm", "smoke"),
        ("fire extinguisher", "extinguisher"),
        ("fume extraction", "extraction"),
        ("earthed mat", "wrist strap"),
        ("fridge for paste", "fridge"),
        ("cut-resistant gloves", "cut-resistant gloves"),
        ("nitrile gloves", "nitrile gloves"),
        ("safety glasses", "safety glasses"),
        ("hearing protection", "hearing protection"),
        ("heat gloves", "heat gloves"),
        ("fire blanket", "fire blanket"),
        ("first aid kit", "first aid kit"),
        ("props for lifted axes", "props for lifted axes"),
        ("alarm that calls a phone", "calls a phone"),
        ("warning signs", "warning signs"),
        ("welding protection", "welding protection"),
        ("personal locks", "personal locks"),
    ];
    let mut gone: Vec<String> =
        need.iter().filter(|n| !bill.iter().any(|b| b.contains(n.1))).map(|n| n.0.into()).collect();
    // from the order line, because a note may speak of a lock without one
    let locks: Vec<String> = (d.rows("Parts/to_order.csv").iter())
        .filter(|r| r["item"].contains("guard lock"))
        .map(|r| format!("{}{}", &r["item"], &r["specification"]))
        .collect();
    let release = |x: &String| x.contains("escape release inside") && x.contains("opens it from inside");
    if locks.is_empty() || !locks.iter().all(release) {
        gone.push("escape release of the door locks".into());
    }
    none("safety.parts_bought", "Safety equipment the papers rely on but nobody buys", "kinds", &gone, 99)
        .basis("search of data/cost_lines.csv and Parts/to_order.csv")
}

/// Strangers are asked to do these tests. Does each one say what can hurt, who should do it and what comes first?
fn trials(d: &Design) -> Finding {
    let (a, b) = (d.rows("Papers/trials.csv"), d.rows("../planning/trials.csv"));
    let all: Vec<(&str, &Row)> = a.iter().map(|r| (&r["no"], r)).chain(b.iter().map(|r| (&r["id"], r))).collect();
    let need = ["what_can_hurt", "who", "before_you_start"];
    let bare: Vec<String> = all.iter().filter(|t| !filled(t.1, &need)).map(|t| t.0.into()).collect();
    let q = "Trials that do not say what can hurt, who should do it and what to do first";
    none("safety.trials_safe", q, "trials", &bare, 8)
        .basis("our own rule")
        .note(format!("{} trials. That a text is there does not mean that it is complete.", all.len()))
}

/// Do wiring, logic and the promises of safety.csv fit together? The faults themselves are played by evals/safetylogic.py, its table is read here.
fn wiring(d: &Design) -> Finding {
    let id = "safety.function_wiring";
    let q = "Faults in wiring and logic of the safety circuit";
    let lists =
        ["wiring", "logic", "contacts", "faults", "cables"].map(|n| d.rows_if(&format!("Electrical/Safety/{n}.csv")));
    let [Some(wires), Some(logic), Some(contacts), Some(faults), Some(cables)]: [Option<Rows>; 5] = lists else {
        return missing(id, q, "ISO 13849-2", "No wiring list, no logic or no fault table.");
    };
    let ends_of = ["from_device", "from_terminal", "to_device", "to_terminal"];
    let mut bad: Vec<String> = (wires.iter())
        .filter(|w| !filled(w, &ends_of))
        .map(|w| format!("wire {} has an open end", &w["wire"]))
        .collect();
    let mut ends: BTreeSet<(&str, &str)> = BTreeSet::new();
    for w in wires.iter() {
        ends.insert((&w["from_device"], &w["from_terminal"]));
        ends.insert((&w["to_device"], &w["to_terminal"]));
    }
    let promises = d.rows("Electrical/safety.csv");
    let inputs = |f: &str| &promises.iter().find(|r| &r["function"] == f).expect("safety function")["inputs"];
    let stops = num(inputs("Emergency stop").split_whitespace().next().unwrap()) as usize;
    let doors = d.rows("Frame/guard.csv").iter().filter(|r| &r["kind"] == "door").count();
    let wired = |device: &str, t: &str| ends.contains(&(device, t));
    for i in 1..=stops {
        let s = format!("S{i}");
        let open = ["11", "12", "21", "22"].into_iter().filter(|t| !wired(&s, t));
        bad.extend(open.map(|t| format!("button {s}, contact {t} not wired")));
    }
    for i in 1..=doors {
        for (k, terminals) in [("B", &["11", "12", "21", "22", "R+", "S+", "0V"][..]), ("SB", &["13", "14"][..])] {
            let s = format!("{k}{i}");
            let open = terminals.iter().filter(|t| !wired(&s, t));
            bad.extend(open.map(|t| format!("door {i}: {s}:{t} not wired")));
        }
    }
    let devices: BTreeSet<&str> = ends.iter().map(|e| e.0).collect();
    for v in devices {
        let over = |k: &str, most: usize| found(&format!(r"^{k}(\d+)$"), v).is_some_and(|n| num(&n) > most as f64);
        if over("S", stops) || over("B", doors) {
            bad.push(format!("too many: {v}"));
        }
    }
    // every field cable is on the list, is bought and has enough cores
    let bought = d.rows("Parts/to_order.csv");
    let field: BTreeSet<&str> = wires.iter().map(|w| &w["cable"]).filter(|c| *c != "cabinet").collect();
    for c in field {
        let used = wires.iter().filter(|w| &w["cable"] == c).count();
        let take = cables.iter().rfind(|r| &r["cable"] == c).map_or("", |r| &r["take"]);
        let cores = found(r"(\d+) x", take).map_or(0.0, |n| num(&n));
        if used as f64 > cores {
            bad.push(format!("cable {c} needs {used} cores and has {cores}"));
        }
        if !bought.iter().any(|r| &r["item"] == take) {
            let what = if take.is_empty() { "nothing" } else { take };
            bad.push(format!("cable {c}: {what} is not on the buying list"));
        }
    }
    let is_digit = |i: &str| i.bytes().all(|b| b.is_ascii_digit());
    let mut done: HashSet<&str> = HashSet::new();
    for r in logic.iter() {
        for i in r["inputs"].split_whitespace() {
            let terminal = is_digit(i) && (1.0..=24.0).contains(&num(i));
            if !terminal && !done.contains(i) {
                bad.push(format!("{} uses {i} before it exists", &r["name"]));
            }
            if is_digit(i) && !wired("A1", i) {
                bad.push(format!("terminal {i} of the controller is used by {} but not wired", &r["name"]));
            }
        }
        done.insert(&r["name"]);
    }
    for c in contacts.iter().filter(|c| c["device"].starts_with(['S', 'B', 'R', 'F', 'O'])) {
        let open = [&c["terminal_a"], &c["terminal_b"]].into_iter().filter(|t| !wired(&c["device"], t));
        bad.extend(open.map(|t| format!("{}:{t} not in the wiring", &c["device"])));
    }
    let slow = d.rows("Electrical/stopping.csv").iter().map(|r| r.f("stop_s")).fold(0.0, f64::max);
    let time: HashMap<&str, f64> = logic.iter().map(|r| (&r["name"], r.f("value"))).collect();
    let after = found(r"(\d+) s after", inputs("Door stays locked until nothing can move"));
    let promise = num(&after.expect("the promise of the door locks names its seconds"));
    let power = time.get("POWER").copied().unwrap_or(0.0);
    if power < slow || power > 2.0 {
        bad.push(format!("power goes after {power} s, the longest stop takes {slow} s"));
    }
    let still = time.get("STILL").copied().unwrap_or(0.0);
    if still < promise {
        bad.push(format!("locks open after {still} s instead of {promise} s"));
    }
    let harm = faults.iter().filter(|f| &f["dangerous"] != "no");
    bad.extend(harm.map(|f| format!("{}: {}", &f["fault"], &f["dangerous"])));
    // the table must belong to this wiring: every wire is broken once in it
    let played: HashSet<&str> = faults.iter().map(|f| &f["fault"]).collect();
    for w in wires.iter() {
        let [a, b, c, e] = ends_of.map(|k| &w[k]);
        if !played.contains(format!("wire {} broken, {a}:{b} to {c}:{e}", &w["wire"]).as_str()) {
            bad.push(format!("wire {} is missing in the fault table", &w["wire"]));
        }
    }
    none(id, q, "faults", &bad, 3)
        .basis("ISO 13849-2, every single fault played by evals/safetylogic.py")
        .note(format!(
            "{} wires, {} blocks, {} single faults. A licensed electrician and a competent person still have to sign, tests V1 to V5.",
            wires.len(),
            logic.len(),
            faults.len()
        ))
}

const FAN: f64 = 1060.0; // m³/h of the shop extractor with a free pipe
const REAL: f64 = 0.6; // share left behind hose and hoods: assumption
const NEAR: f64 = 300.0; // m³/h of air that moves past a person at a bench, assumption (3 to 30 m³ a minute are usual)

/// Is there enough air at every hood, and does the person at it breathe less than the limit?
fn fumes(d: &Design) -> Vec<Finding> {
    let p = d.rows("inputs/fumes.csv");
    let alone: f64 = p.iter().filter(|p| p["damper"].is_empty()).map(|p| p.f("air_m3_h")).sum();
    let total = alone + p.iter().filter(|p| !p["damper"].is_empty()).map(|p| p.f("air_m3_h")).fold(0.0, f64::max);
    let (mut short, mut worst) = (vec![], Worst::most());
    for r in p.iter() {
        let (area, speed) = (r.f("opening_m2"), r.f("air_speed_m_s"));
        let hood = 0.75 * (10.0 * r.f("distance_m").powi(2) + area);
        let need = 3600.0 * speed * if &r["kind"] == "hood" { hood } else { area };
        let have =
            (p.iter().filter(|q| r["place"].starts_with(&q["place"]))).map(|q| q.f("air_m3_h")).fold(0.0, f64::max);
        let limit = &r["limit_mg_m3"];
        if have < need || limit.is_empty() && r.f("made_mg_h") != 0.0 {
            short.push(r["place"].to_string());
        }
        if !limit.is_empty() {
            let free = r.f("made_mg_h") * (1.0 - r.f("caught"));
            let level = free / total + if &r["person_at_it"] == "yes" { free / NEAR } else { 0.0 };
            worst.see(level / num(limit), format!("{}, {}", &r["place"], &r["substance"]));
        }
    }
    for m in ["N09", "H-Polymer"] {
        let there = d.rows("data/axes.csv").iter().any(|r| &r["machine"] == m);
        if there && !p.iter().any(|p| p["place"].contains(m)) {
            short.push(m.into());
        }
    }
    let q = "Air that all fume hoods need over what the extractor gives, places without enough air count double";
    vec![
        most("safety.fumes", "Fume in the breath over its exposure limit, worst place", worst.value(), "", 1.0)
            .worst(worst.at)
            .basis("near and far field, limits of Safe Work Australia, November 2026")
            .note("Calculated with assumed amounts. Test V10 has to measure it."),
        most("safety.fume_air", q, total / (FAN * REAL) + 2.0 * short.len() as f64, "", 1.0)
            .worst(if short.is_empty() { "extractor".into() } else { short.join(", ") })
            .basis("Q = 0.75 v (10 x² + A) for a hood with flange, Q = v A for a box")
            .note(format!("{total:.0} m3/h")),
    ]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = hazards(d);
    out.extend([functions(d), lock(d), parts(d), trials(d), wiring(d)]);
    out.extend(fumes(d));
    out.push(missing(
        "safety.noise",
        "Noise at the operator place",
        "ISO 11202, limit 85 dB(A)",
        "Only a measurement can answer this.",
    ));
    out
}
