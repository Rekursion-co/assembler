//! Cost: does the price stay inside the limit, does it cover everything that is wired, and how much of it is a guess?

use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;

use super::{fitting, gauging, milling, motormaking, turning};
use crate::judge::{Finding, least, most, none};
use crate::runner;
use crate::table::{Design, Edit, found, num, re};

const LIMIT: f64 = 162_075.0; // US dollars, set by the owner as 250,000 Australian dollars. Parts of one line, without tools, workshop and work

fn total(d: &Design) -> Finding {
    let t = d.rows("data/cost_parts_only.csv");
    let r = t.iter().find(|r| &r["what"] == "Total").map(|r| r.f("mid_USD"));
    most("cost.parts_total", "Price of all parts of one line, middle estimate with reserve", r, "USD", LIMIT)
        .basis("data/cost_parts_only.csv")
        .note("About a third of the money rests on guesses. The high estimate is far above the limit.")
}

/// Every sensor cable of a machine has to be in the buying list. Power cables are left out: their lines also hold the feeds of the rails.
fn cables(d: &Design) -> Finding {
    let signal =
        |f: &str| d.rows(f).iter().filter(|w| w["cable"].contains("signal") && w.f("cores") > 0.0).count() as f64;
    let wired: f64 = d.of_machines(r"^wires.*\.csv$").iter().map(|f| signal(&f.1)).sum();
    let runs: f64 = (d.rows("Electrical/terminals_to_buy.csv").iter())
        .filter(|r| found(r"signal cable \d", &r["item"]).is_some())
        .map(|r| num(&found(r"(\d+) runs", &r["what"]).expect("a cable line names its runs")))
        .sum();
    let less = (wired - runs).max(0.0);
    most("cost.cables_counted", "Signal cables that are drawn but not on the buying list", less, "cables", 0.0)
        .worst(format!("{wired} drawn, {runs} runs bought"))
        .basis("count of wires*.csv against terminals_to_buy.csv")
}

fn unpriced(d: &Design) -> Finding {
    let bad: Vec<String> = (d.rows("data/cost_lines.csv").iter())
        .filter(|r| r.f("quantity") > 0.0 && &r["basis"] == "NONE")
        .map(|r| r["name"].into())
        .collect();
    none("cost.unpriced", "Lines of the price list without a price", "lines", &bad, 3).basis("data/cost_lines.csv")
}

/// Sorts the buying list into families again and compares the sums with the review of what we buy.
fn sourced(d: &Design) -> Finding {
    let rules = d.rows("../planning/sourced_rules.csv");
    let (mut sums, mut bad): (BTreeMap<String, f64>, Vec<String>) = Default::default();
    for r in d.rows("data/cost_lines.csv").iter() {
        if !["order", "slides", "control", "central", "material", "contract"].contains(&&r["group"]) {
            continue;
        }
        let mut hit: Vec<&str> = rules
            .iter()
            .filter(|q| q["group"] == r["group"] && re(&q["match"]).is_match(&r["name"]))
            .filter(|q| q["except"].is_empty() || !re(&q["except"]).is_match(&r["name"]))
            .map(|q| &q["family"])
            .collect();
        hit.dedup();
        match hit[..] {
            [f] => *sums.entry(f.into()).or_default() += if r["mid_USD"].is_empty() { 0.0 } else { r.f("mid_USD") },
            _ => bad.push(format!("{} is in {} families", &r["name"], hit.len())),
        }
    }
    let told = d.rows("../planning/sourced.csv");
    for r in told.iter() {
        let sum = sums.remove(&r["family"]).unwrap_or(0.0);
        if (sum - r.f("parts_USD")).abs() > 1.0 {
            bad.push(format!("{}: {sum:.0} USD in the list", &r["family"]));
        }
        if !["", "NO DATA"].contains(&&r["saves_parts_USD"]) && r.f("saves_parts_USD") > sum {
            bad.push(format!("{} saves more than it costs", &r["family"]));
        }
    }
    bad.extend(sums.into_keys().map(|f| format!("{f} is missing in the review")));
    none("cost.sourced", "Faults in the review of everything that we buy", "faults", &bad, 3)
        .basis("planning/sourced.csv against design/data/cost_lines.csv, sorted again")
}

/// What the sensors that N22 calibrates save in the first factory, over the price of N22. A board house makes their boards.
fn sensors_pay(d: &Design) -> Finding {
    let mut lost = vec![];
    let mut saves = 0.0;
    for kind in ["T1", "G1", "I1", "F1"] {
        let t = d.rows_if(&format!("../electronics/{kind}/savings.csv"));
        match t.as_ref().and_then(|t| t.iter().find(|r| &r["name"] == "saving.first_factory_USD")) {
            Some(r) if &r["value"] != "NO DATA" => saves += r.f("value"),
            _ => lost.push(kind),
        }
    }
    let own: Option<f64> = (d.rows("Modules/N22/price.csv").iter().filter(|r| &r["group"] != "total"))
        .map(|r| if &r["USD"] == "NO DATA" { None } else { Some(r.f("USD")) })
        .sum();
    let times = own.filter(|_| lost.is_empty()).map(|o| saves / o);
    let shown = if lost.is_empty() {
        format!("{saves:.0} USD saved, {:.0} USD for N22", own.unwrap_or(0.0))
    } else {
        format!("no price for {}", lost.join(", "))
    };
    least("cost.sensors_pay", "Money that our own sensors save in the first factory, over the price of N22", times, "x", 3.0)
        .worst(shown)
        .basis("electronics/T1, G1, I1 and F1/savings.csv against Modules/N22/price.csv, parts only, boards from a board house")
        .note("The work of the person at the bench is not counted, like all work in this price.")
}

/// What the boards save in one factory, over the price of the machine that makes them. Freight and reserve count on both sides.
fn module_pays(d: &Design) -> Finding {
    let review = d.rows("../planning/sourced.csv");
    let saves: Option<f64> = (review.iter().filter(|r| &r["state"] == "now" && &r["made_by"] == "N21"))
        .map(|r| if &r["saves_parts_USD"] == "NO DATA" { None } else { Some(r.f("saves_parts_USD")) })
        .sum();
    let own: Option<f64> = (d.rows("Modules/N21/price.csv").iter().filter(|r| &r["group"] != "total"))
        .map(|r| if &r["USD"] == "NO DATA" { None } else { Some(r.f("USD")) })
        .sum();
    let times = saves.zip(own).map(|(a, b)| a / b);
    let f = least("cost.module_pays", "Money that the boards of N21 save, over the price of N21", times, "x", 2.0)
        .basis("electronics/*/savings.csv against Modules/N21/price.csv, parts only");
    // a board house can assemble the same boards. What is left for the module is the price of that work
    let alone: f64 = ["R1", "D4"]
        .iter()
        .map(|b| {
            let t = d.rows(&format!("../electronics/{b}/savings.csv"));
            let of = |n: &str| t.iter().find(|r| &r["name"] == n).map_or(f64::NAN, |r| r.f("value"));
            of("saving.made_here_USD") - of("saving.first_factory_USD")
        })
        .sum();
    match saves.zip(own) {
        Some((a, b)) => f.worst(format!("{a:.0} USD saved, {b:.0} USD for the module")).note(format!(
            "Nearly all of it comes from the boards and not from the module: a board house can assemble them too, for {alone:.0} USD a factory. Against that the module has paid for itself after {:.0} factories, or earlier with other boards.",
            (b / alone).ceil()
        )),
        None => f,
    }
}

/// One step on the way from the line that buys everything to the line that is planned.
struct Step {
    state: &'static str, // planned: decided by the owner. proof first: decided, but a finding forbids it today. open: not decided
    what: String,
    usd: f64, // with freight and reserve. Below zero: the line gets cheaper
    needs: &'static str,
}

/// Every cell and every board that changes the price of the parts, each from its own tables.
fn steps(d: &Design) -> Vec<Step> {
    let all = d.rows("data/cost_parts_only.csv");
    let bought = all.iter().find(|r| &r["what"] == "Total").map_or(f64::NAN, |r| r.f("mid_USD"));
    // reserve of 20 % on everything, freight, duty and spares of 17 % on what comes ready-made
    let ready = 1.2 * 1.17;
    let from = |file: &str, name: &str| {
        let t = d.rows(file);
        t.iter().find(|r| &r["name"] == name).map_or(f64::NAN, |r| r.f("value"))
    };
    let saves = |kind: &str| from(&format!("../electronics/{kind}/savings.csv"), "saving.first_factory_USD") * ready;
    let n22: f64 = (d.rows("Modules/N22/price.csv").iter().filter(|r| &r["group"] != "total"))
        .map(|r| r.f("USD") * if &r["group"] == "bought" { ready } else { 1.2 })
        .sum();
    // D4 may not carry an axis that can fall before F140 is solved. One such axis keeps the whole bought drive
    let up: BTreeSet<String> =
        d.rows("data/axes.csv").iter().filter(|a| &a["dir"] == "z").map(|a| a["axis"].into()).collect();
    let mut drives: BTreeMap<String, bool> = BTreeMap::new();
    for r in d.rows("Electrical/drives.csv").iter().filter(|r| r["motor"].starts_with("CS-")) {
        let one = r["drive"].rsplit_once('.').map_or(&r["drive"], |(a, _)| a);
        *drives.entry(one.into()).or_default() |= up.contains(&r["axis"]);
    }
    let falls = drives.values().filter(|f| **f).count() as f64;
    let lines = d.rows("data/cost_lines.csv");
    let old = lines.iter().find(|l| &l["name"] == "CL57E-4A").map_or(f64::NAN, |l| l.f("each_USD"));
    let table = "../electronics/D4/savings.csv";
    let ours = from(table, "d4.first_factory_USD") / from(table, "boards.all");
    // the brake relays and the brake choppers stay as long as one bought drive needs them, and one board is a spare
    let safe = ((drives.len() as f64 - falls) * (old - ours) - ours) * ready;
    // the same cells with our board at the place of each bought drive
    let own = d.with(
        "data/cost_lines.csv",
        Edit::Rows(Arc::new(move |t| {
            t.iter_mut().filter(|r| &r["name"] == "CL57E-4A").for_each(|r| r.set("each_USD", ours));
        })),
    );
    let lathe = |d: &Design| {
        let [cell, bought, material] = turning::cost(d);
        cell + material - bought
    };
    let axis = |d: &Design| {
        let [cell, lift, _] = fitting::cost(d);
        cell + lift
    };
    let big = |d: &Design| motormaking::more(d) + milling::cost(d).0;
    let step = |state, what: &str, usd, needs| Step { state, what: what.into(), usd, needs };
    vec![
        step("planned", "Everything bought, no cell", bought, "prices of data/cost_lines.csv confirmed"),
        step("planned", "Motor cell, and the motors that it makes", motormaking::more(d), "trials P12 to P15"),
        step("planned", "Mill cell", milling::cost(d).0, "trials P16 to P18"),
        step("planned", "Gauge cell", gauging::cost(d).0, "trials P24 and P25"),
        step("planned", "Axis cell with its share of the tray lift", axis(d), "trials P29 and P30"),
        step("planned", "Rail boards R1", -saves("R1"), "findings F124, F126 and F139"),
        step(
            "planned",
            &format!("Step drives D4 where no axis can fall, {} of {}", drives.len() as f64 - falls, drives.len()),
            -safe,
            "findings F123, F124, F125 and F126",
        ),
        step(
            "planned",
            "Our own sensors, and N22 that calibrates them",
            n22 - saves("T1") - saves("G1") - saves("I1") - saves("F1"),
            "findings F127 to F135",
        ),
        step(
            "proof first",
            &format!("Step drives D4 for the other {falls}, and no more brake relays and choppers"),
            safe - saves("D4"),
            "finding F140: an axis can fall. Also F141 and F142",
        ),
        step("proof first", "Step drives D4 in motor cell and mill cell", big(&own) - big(d), "finding F140"),
        step(
            "open",
            "Lathe cell with our own linear units and screws",
            lathe(&own),
            "trials P21 to P23, and a plan of the line with all five cells",
        ),
        step("open", "The axis cell waits for the second line", -axis(d), "the owner decides (F111)"),
    ]
}

/// The steps as a table, each with the price of the line after it.
fn plan(d: &Design) -> Vec<[String; 5]> {
    let mut sum = 0.0;
    (steps(d).iter())
        .map(|s| {
            sum += s.usd;
            [s.state.into(), s.what.clone(), format!("{:.0}", s.usd), format!("{sum:.0}"), s.needs.into()]
        })
        .collect()
}

const TABLE: &str = "../planning/price_plan.csv";
const HEAD: [&str; 5] = ["state", "what", "change_USD", "line_USD", "needs"];

/// Writes the table of the steps.
pub fn write(d: &Design) -> bool {
    let rows = plan(d);
    rows.iter().for_each(|r| println!("{:12}{:>8}{:>9}  {}", r[0], r[2], r[3], r[1]));
    runner::write(&d.path(TABLE), &HEAD, rows.into_iter());
    true
}

/// The planned line against the limit, once as far as it is allowed today and once with every step that is decided.
fn planned(d: &Design) -> Vec<Finding> {
    let all = steps(d);
    let sum = |states: &[&str]| all.iter().filter(|s| states.contains(&s.state)).map(|s| s.usd).sum::<f64>();
    let (today, whole) = (sum(&["planned"]), sum(&["planned", "proof first"]));
    let rows = plan(d);
    let told = d.rows(TABLE);
    let mut bad: Vec<String> = (rows.iter().zip(told.iter()))
        .filter(|(a, b)| HEAD.iter().zip(a.iter()).any(|(h, v)| &b[*h] != v.as_str()))
        .map(|(a, _)| a[1].clone())
        .collect();
    if rows.len() != told.len() {
        bad.push(format!("{} lines, {} expected", told.len(), rows.len()));
    }
    vec![
        most(
            "cost.plan_line",
            "Price of the parts of one line with four cells and all our own boards and sensors",
            crate::judge::round(whole, 0),
            "USD",
            LIMIT,
        )
        .worst(format!("US${today:.0} as long as no axis that can fall may run on our step drive"))
        .basis("every cell and every board from its own table, with freight and reserve. planning/price_plan.csv has the steps")
        .note("Cells: motor, mill, gauge and axis cell with tray lift. The limit stays (docs/decisions.md). What is left over is finding F111"),
        none("cost.plan_table", "Lines of the price plan that are not up to date", "lines", &bad, 3)
            .basis("planning/price_plan.csv against the same sum worked out here. `verify price` writes it"),
    ]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = vec![total(d), cables(d), unpriced(d), sourced(d), module_pays(d), sensors_pay(d)];
    out.extend(planned(d));
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{faults, judge::Status};

    #[test]
    fn the_review_of_bought_parts_adds_up() {
        let d = Design::here();
        for f in run(&d) {
            println!("{}", f.line());
            // the plan is over the limit, and that is known: finding F111. Everything else has to be right
            assert!(f.status != Status::Fail || f.id == "cost.plan_line", "{} {}", f.id, f.worst);
        }
        let mine: Vec<_> =
            faults::list().into_iter().filter(|f| ["cost.sourced", "cost.plan_table"].contains(&f.notices)).collect();
        assert_eq!(mine.len(), 4);
        for f in mine {
            let after = run(&d.with(f.table, f.change.clone()));
            let hit = after.iter().find(|r| r.id == f.notices).expect("a result with that name");
            assert_eq!(hit.status, Status::Fail, "not noticed: {}", f.name);
        }
    }
}
