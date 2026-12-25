//! Cost: does the price stay inside the limit, does it cover everything that is wired, and how much of it is a guess?

use crate::judge::{Finding, most, none};
use crate::table::{Design, found, num};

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

pub fn run(d: &Design) -> Vec<Finding> {
    vec![total(d), cables(d), unpriced(d)]
}
