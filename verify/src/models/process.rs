//! Process: does the control plan give each job the time, force and heat it needs?
//!
//! Most answers are NO DATA. These jobs can only be proven on a bench, and each names its trial.

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};

use serde_json::Value;

use crate::judge::{Finding, least, missing, most, none};
use crate::table::{Design, Row, array, re, text};

fn commanded(d: &Design) -> Finding {
    let plant = d.json("Control/plant.json");
    let mut plan: HashSet<String> = HashSet::new();
    for m in plant["machines"].as_object().unwrap().values() {
        plan.extend(m["axes"].as_object().unwrap().keys().cloned());
    }
    for r in d.rows("Control/actions.csv").iter() {
        // small motors without a drive are switched on and off like a lamp
        if ["on", "pulse"].contains(&&r["action"]) {
            plan.insert(r["output"].split(' ').next().unwrap().into());
        }
    }
    let gone: Vec<String> = (d.rows("data/axes.csv").iter())
        .filter(|r| ["servo", "micro", "gear", "solenoid"].contains(&&r["type"]))
        .map(|r| r["axis"].to_string())
        .filter(|a| !plan.contains(a) && !plan.contains(&a.replace(' ', "")))
        .collect();
    none("process.axes_commanded", "Driven axes the control plan never moves", "axes", &gone, 6)
        .basis("data/axes.csv against Control/plant.json")
}

/// Outputs that are wired but that no list ever switches, because nobody has decided when.
fn orders(d: &Design) -> Finding {
    let left: BTreeSet<String> = (d.rows("Control/actions.csv").iter())
        .filter(|r| &r["rule"] == "open")
        .map(|r| format!("{} {}", &r["machine"], &r["output"]))
        .collect();
    let left: Vec<String> = left.into_iter().collect();
    none("process.orders_open", "Wired outputs without a decision when they switch", "outputs", &left, 4)
        .basis("Control/actions.csv")
}

fn nozzle(d: &Design) -> Finding {
    let has = d.rows("Machines/N08/wires.csv").iter().any(|w| w["device"].contains("acuum"));
    let q = "The placing machine N08 can switch and check its vacuum";
    least("process.nozzle_vacuum", q, has as i32 as f64, "yes/no", 1.0).worst("N08").basis("Machines/N08/wires.csv")
}

/// Way of the tool for each turn of saw and lathe, from the job lists. The step with most feed counts.
fn cutting(d: &Design) -> Vec<Finding> {
    let jobs = [
        ("process.saw_feed", "H-Stock-saw", "R6", "Z5", 0.0, -56.0, 3.0, "60 teeth at 0.05 mm"),
        ("process.lathe_feed", "H-Turning", "R5", "X1", -10.0, -14.1, 0.08, "parting tool of 2 mm in aluminium"),
    ];
    let one = |(id, m, spindle, feed, a, b, limit, why): (&str, &str, &str, &str, f64, f64, f64, &str)| {
        let moves = d.rows(&format!("Machines/{m}/moves.csv"));
        let mut steps: BTreeMap<(&str, &str), HashMap<&str, &Row>> = BTreeMap::new();
        for r in moves.iter().filter(|r| !r["sequence"].contains("(way back)")) {
            let axis = r["axis"].split('/').nth(1).unwrap();
            steps.entry((&r["sequence"], &r["step"])).or_default().insert(axis, r);
        }
        let mut worst: Option<f64> = None;
        for q in steps.values() {
            let Some(f) = q.get(feed) else { continue };
            let (x, y) = (f.f("start"), f.f("target"));
            let turns = q.get(spindle).map_or(0.0, |s| (s.f("target") - s.f("start")).abs() / 360.0);
            let into = (y < x) == (b < a) && x.min(y) < a; // moves on into the metal
            if into {
                let v = if turns > 0.0 { (y - x).abs() / turns } else { 999.0 };
                worst = Some(worst.unwrap_or(0.0).max(v));
            }
        }
        most(id, &format!("Feed of {m} for each turn of its spindle"), worst, "mm", limit)
            .worst(m)
            .basis(why)
            .note("Speed and coolant have to be proven with ten cuts.")
    };
    jobs.map(one).into()
}

/// Every bought part of the first product stands on the list under its order code, in a quantity for at least five products. Steel, plastic and paste by their names.
fn consumables(d: &Design) -> Finding {
    let id = "process.consumables";
    let q = "Materials for the first product that nobody buys, or too few for five products";
    let Some(bill) = d.rows_if("Product/SB8/parts.csv").filter(|b| !b.is_empty()) else {
        return most(id, q, 1.0, "kinds", 0.0).worst("no product is chosen");
    };
    let fill: Vec<(String, f64)> = (d.rows("data/cost_lines.csv").iter())
        .filter(|r| r["name"].starts_with("First fill"))
        .map(|r| (format!("{} {}", &r["name"], &r["what"]).to_lowercase(), r.f("quantity")))
        .collect();
    let leads = d.rows("Product/SB8/leads.csv");
    let lead = &leads[0];
    let words = |t: &str, n: usize| t.to_lowercase().split_whitespace().take(n).collect::<Vec<_>>().join(" ");
    let mut need: Vec<(String, String, f64)> = [
        ("solder paste", "solder paste", 1.0),
        ("stencil", "stencil for board sb8", 1.0),
        ("filament", "filament petg", 1.0),
        ("bare boards", "bare boards sb8", 5.0),
        ("lamp", "led 0805 green", 45.0),
        ("resistor", "resistor 10k 0805", 45.0),
        ("insert", "insert m3x5.7", 20.0),
    ]
    .map(|(k, w, n)| (k.into(), w.into(), n))
    .into();
    let terminal = lead["terminal"].split_whitespace().last().unwrap_or("").to_lowercase();
    need.push(("terminals".into(), terminal, 10.0 * lead.f("number")));
    need.push(("wire".into(), words(&lead["wire"], 3), 5.0 * lead.f("number") * lead.f("length_mm") / 1000.0));
    for r in bill.iter().filter(|r| re(r"^(J|P|SC)\d").is_match(&r["part"])) {
        let code = r["order_code"].to_lowercase();
        let short = if r["order_code"].contains("ISO") { code.splitn(3, ' ').last().unwrap().into() } else { code };
        need.push((r["part"].into(), short, 5.0 * r.f("number")));
    }
    let gone: Vec<String> = need
        .into_iter()
        .filter(|(_, w, n)| fill.iter().filter(|f| f.0.contains(w)).map(|f| f.1).sum::<f64>() < *n)
        .map(|n| n.0)
        .collect();
    none(id, q, "kinds", &gone, 99).basis("Product/SB8/parts.csv and leads.csv against data/cost_lines.csv")
}

/// Every job of the list for the line has a machine list behind it, and its machines stand still for each other where the list says so.
fn line_list(d: &Design) -> Finding {
    let t = d.rows("inputs/line.csv");
    let (plant, made) = (d.json("Control/plant.json"), d.json("Control/products.json"));
    let list = |v: &Value, m: &str, j: &str| !array(&v[m]["moves"][j]).is_empty();
    let mut bad = vec![];
    for (i, r) in t.iter().enumerate() {
        let (m, j, step) = (&r["machine"], &r["job"], &r["step"]);
        if !m.is_empty() && !list(&plant["machines"], m, j) && !list(&made, m, j) {
            bad.push(format!("{step}: no list {j}"));
        }
        if r["needs"].split_whitespace().any(|n| !t[..i].iter().any(|q| &q["step"] == n)) {
            bad.push(format!("{step}: needs a step that does not come before it"));
        }
        if !r["at"].is_empty() {
            let waits = &made[r["at"].split('@').next().unwrap()]["waits"];
            let there = |w: &Value| w.as_object().is_some_and(|w| w.values().any(|s| text(s) == step));
            if !waits.as_object().is_some_and(|w| w.values().any(there)) {
                bad.push(format!("{step}: its neighbour does not wait"));
            }
        }
    }
    if t.len() < 10 {
        bad.push("hardly any steps".into());
    }
    none("process.line_list", "Steps of the line that nobody can start", "steps", &bad, 4)
        .basis("inputs/line.csv against Control/plant.json and products.json")
}

/// N11 leaves the last turn to a person. Eight simulated screws, good and bad: does the rule on the form (turns until the click) tell them apart?
fn screw_check(d: &Design) -> Finding {
    let id = "process.screw_check";
    let (plant, made) = (d.json("Control/plant.json"), d.json("Control/products.json"));
    let study = array(&plant["machines"]["N11"]["moves"]["nominal"]);
    let list = array(&made["N11"]["moves"]["SB8"]);
    let list = if list.is_empty() { study } else { list };
    let deep = |v: &Value| v["to"]["N11/Z3"].as_f64().unwrap_or(0.0);
    let full = study.iter().map(deep).fold(f64::INFINITY, f64::min);
    let least = list.iter().filter(|m| !m["to"]["N11/R4"].is_null()).map(deep).fold(f64::INFINITY, f64::min);
    let left = (least - full) / 0.5; // turns of M3 before the head touches
    let form = d.rows_if("Papers/hand_steps_form.csv").and_then(|t| t.iter().find(|r| &r["step"] == "TQ1").cloned());
    let tool =
        d.rows("data/cost_lines.csv").iter().any(|r| r["name"].contains("Tool for products: torque screwdriver"));
    let (Some(form), true) = (form, tool) else {
        return most(id, "Bad screws that the rule of work step TQ1 lets pass", 8.0, "screws", 0.0)
            .worst("no tool or no form")
            .basis("Papers/hand_steps_form.csv");
    };
    let (lo, hi) = (form.f("least"), form.f("most"));
    let up = 0.1; // turn from touching to 0.5 Nm: board, washer face and screw are stiff
    let spread = 0.2; // turn: 0.1 mm in the height of the foot or of the feeder
    let good = [-spread, 0.0, spread].map(|v| left + up + v);
    // crooked, screw too long for the hole, chip under the thread, insert turns, thread gone
    let bad = [0.1, 0.5 * left, left - 0.5, 99.0, 99.0];
    let on = |t: &f64| lo <= *t && *t <= hi;
    let wrong = good.iter().filter(|t| !on(t)).count() + bad.iter().filter(|t| on(t)).count();
    let q = "Simulated screws, good and bad, that the rule of work step TQ1 judges wrongly";
    most(id, q, wrong as f64, "screws", 0.0)
        .worst(format!("{left:.1} turns left by N11, window {lo} to {hi}"))
        .basis("Control/products.json, Papers/hand_steps_form.csv. Height of the parts within 0.1 mm is an assumption")
        .note("The torque itself is trial P06.")
}

/// The form for the crimps asks for the limits of the maker, and N07 bares the wire inside his window.
fn crimp_rule(d: &Design) -> Finding {
    // sheet ATS-639004500 for 43030-0001 on AWG 20
    let (height, pull, bare) = ((0.91, 0.99), 57.9, 2.54..=2.92);
    let form = d.rows_if("Papers/hand_steps_form.csv");
    let line = |k: &str| form.as_ref().and_then(|t| t.iter().rfind(|r| &r["value_of"] == k).cloned());
    let mut bad = vec![];
    for k in ["height left", "height right"] {
        if !line(k).is_some_and(|r| r.f("least") >= height.0 && r.f("most") <= height.1) {
            bad.push(k.to_string());
        }
    }
    if !line("pull, 5 s").is_some_and(|r| (0.4 * pull..=0.7 * pull).contains(&r.f("least"))) {
        bad.push("pull".into());
    }
    match d.rows_if("Product/SB8/leads.csv").filter(|t| !t.is_empty()) {
        None => bad.push("no lead chosen".into()),
        Some(t) => {
            let off = t.iter().filter(|r| !bare.contains(&r.f("strip_mm")));
            bad.extend(off.map(|r| format!("{} bared length", &r["lead"])));
        }
    }
    for t in ["crimp height micrometer", "force gauge"] {
        if !d.rows("data/cost_lines.csv").iter().any(|r| r["name"].contains(t)) {
            bad.push(t.into());
        }
    }
    let q = "Crimp checks that are missing or wider than the maker of the terminal allows";
    none("process.crimp_rule", q, "checks", &bad, 99)
        .basis("Papers/hand_steps_form.csv, Product/SB8/leads.csv. Limits: Molex sheet ATS-639004500")
        .note("Whether N07 keeps them is trial P01.")
}

/// Every lead of the line passes a person with the 250 V tester: work step, limit and form exist, and the list of the line sends it there.
fn hand_test(d: &Design) -> Finding {
    let mut bad = vec![];
    let page = "Papers/Insulation_test.md";
    if !d.exists(page) || !d.text(page).contains("Work step HV1") {
        bad.push("no work step".to_string());
    }
    let form = d.rows_if("Papers/insulation_form.csv").filter(|t| !t.is_empty());
    if !form.is_some_and(|t| t.iter().all(|r| r.f("limit_Mohm") > 0.0)) {
        bad.push("no form with limits".into());
    }
    for r in d.rows("inputs/line.csv").iter() {
        if ["E-Harness", "E-Distribution"].contains(&&r["machine"]) && !r["after"].contains("HV") {
            bad.push(r["step"].into());
        }
    }
    none("process.hand_test", "Leads and wiring that skip the insulation test by hand", "gaps", &bad, 99)
        .basis("Papers/Insulation_test.md, insulation_form.csv and inputs/line.csv")
        .note("Whether a person finds ten spoiled samples is trial T17.")
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = vec![commanded(d), orders(d), nozzle(d)];
    out.extend(cutting(d));
    out.extend([consumables(d), line_list(d), hand_test(d), screw_check(d), crimp_rule(d)]);
    let trials = [
        (
            "crimp",
            "Crimp height and pull-out force of N07",
            "bench trial, 30 leads",
            "Terminal Molex 43030-0001 on UL1007 AWG 20. Limits in Product/SB8/README.md, checks in Papers/Hand_steps_SB8.md. No lead has been made.",
        ),
        (
            "paste",
            "Paste height and position after N16",
            "bench trial, 30 boards",
            "Stencil, trial board, frame and alignment are ready in design/Stencils, the openings of the first product in Product/SB8. Nobody has printed yet.",
        ),
        (
            "reflow",
            "Temperature curve on the board in N09",
            "thermocouple on a coupon, 30 runs",
            "The simulated curve is in heat.solder_curve and heat.solder_sure. How much heat the moving air brings to the board is not measured.",
        ),
        (
            "pick",
            "Parts lost by the nozzle of N08",
            "1,000 picks",
            "Vacuum, valve and sensor are switched and tested in the simulation only.",
        ),
        (
            "coil",
            "Tension and resistance of coils from E-Winder",
            "5 coils per recipe",
            "The number of turns comes from the study, no coil has been wound.",
        ),
        ("cutting", "Force and finish of sawing, parting and milling", "10 cuts each", "See process.saw_feed."),
        (
            "screwing",
            "Torque reached by N11",
            "20 screws into a load cell",
            "N11 stops one turn before the head touches. A person tightens with a torque screwdriver of 6 % (work step TQ1). No screw has been tried.",
        ),
    ];
    out.extend(trials.map(|(id, q, how, note)| missing(&format!("process.{id}"), q, how, note)));
    out
}
