//! Cost: does the price stay inside the limit, does it cover everything that is wired, and how much of it is a guess?

use std::collections::BTreeMap;

use crate::judge::{Finding, least, most, none};
use crate::table::{Design, found, num, re};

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

pub fn run(d: &Design) -> Vec<Finding> {
    vec![total(d), cables(d), unpriced(d), sourced(d), module_pays(d), sensors_pay(d)]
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
            assert_ne!(f.status, Status::Fail, "{} {}", f.id, f.worst);
        }
        let mine: Vec<_> = faults::list().into_iter().filter(|f| f.notices == "cost.sourced").collect();
        assert_eq!(mine.len(), 2);
        for f in mine {
            let after = run(&d.with(f.table, f.change.clone()));
            let hit = after.iter().find(|r| r.id == f.notices).expect("a result with that name");
            assert_eq!(hit.status, Status::Fail, "not noticed: {}", f.name);
        }
    }
}
