//! Cost: does the price stay inside the limit, does it cover everything that is wired, and how much of it is a guess?

use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;

use super::{first_line, fitting, gauging, milling, motormaking, turning};
use crate::judge::{Finding, least, most, none};
use crate::runner;
use crate::table::{Design, Edit, Row, found, num, re};

/// US dollars, set by the owner on 28 December 2026. Before that it was 162,075, which is 250,000 Australian dollars.
/// Parts of one line, without tools, workshop and work.
pub const LIMIT: f64 = 150_000.0;

/// Metal and plastic of the made parts of a cell as its cut list buys them, and what shops outside do to them, in US$ without
/// freight and reserve.
pub fn blanks(d: &Design, cell: &str) -> (f64, f64) {
    let prices = d.rows("inputs/cell_metal.csv");
    let list = d.rows(&format!("{cell}/build/cut_list.csv"));
    let metal = list.iter().map(|r| {
        let one = prices.iter().find(|p| r["material"].starts_with(&p["material"]));
        r.f("buy_kg") * one.unwrap_or_else(|| panic!("no price a kg of {}", &r["material"])).f("usd_per_kg")
    });
    let shops = d.rows("inputs/cell_outside.csv");
    let work = shops.iter().filter(|r| &r["cell"] == cell).map(|r| r.f("hours") * r.f("usd_per_hour"));
    (metal.sum(), work.sum())
}

/// What the parts of the price list cost with freight, spares and reserve.
pub fn bought(d: &Design) -> f64 {
    let t = d.rows("data/cost_parts_only.csv");
    t.iter().find(|r| &r["what"] == "Total").map_or(f64::NAN, |r| r.f("mid_USD"))
}

fn total(d: &Design) -> Finding {
    let (all, first) = (bought(d), bought(&first_line::first(d)));
    let share = |t: &Design| {
        let lines = t.rows("data/cost_lines.csv");
        let sum = |guess: bool| {
            (lines
                .iter()
                .filter(|l| ["order", "slides", "control", "central", "material", "contract"].contains(&&l["group"])))
            .filter(|l| !guess || &l["basis"] == "guess")
            .map(|l| l.f("mid_USD"))
            .sum::<f64>()
        };
        100.0 * sum(true) / sum(false)
    };
    most(
        "cost.parts_total",
        "Price of the parts of the first line, everything bought, with freight, spares and reserve",
        crate::judge::round(first, 0),
        "USD",
        LIMIT,
    )
    .worst(format!("US${all:.0} with every place of the study"))
    .basis("data/cost_lines.csv less what the places use that wait in planning/first_line.csv")
    .note(format!(
        "{:.0} % of the money for parts rests on guesses. The high estimate is far above the limit.",
        share(d)
    ))
}

/// Every sensor cable of a machine has to be in the buying list. Power cables are left out: their lines also hold the feeds of the rails.
/// The blanks of brackets and stage parts, weighed once more by their names in the cut list.
fn stage_metal(d: &Design) -> Finding {
    let names = |file: &str, column: &str, before: &str| -> BTreeSet<String> {
        d.rows(file).iter().map(|r| format!("{before}{}", &r[column])).collect()
    };
    let mut ours = names("Stages/adapters.csv", "no", "bracket ");
    ours.extend(names("Stages/stageparts.csv", "name", ""));
    let weigh = |r: &Row| {
        let all: Vec<&str> = r["for"].split(';').map(str::trim).collect();
        r.f("kg") * all.iter().filter(|x| ours.contains(**x)).count() as f64 / all.len() as f64
    };
    // a rack is cut from the rack bars of the order, which are paid there
    let kg: f64 = d.rows("Parts/cut_list.csv").iter().filter(|r| !r["material"].contains("rack")).map(weigh).sum();
    let paid: f64 = (d.rows("data/cost_lines.csv").iter())
        .filter(|l| l["what"].starts_with(first_line::STAGES))
        .map(|l| l.f("quantity") / first_line::SAWN)
        .sum();
    let text = "Metal of brackets and stage parts between the price and the cut list";
    most("cost.stage_metal", text, (paid - kg).abs(), "kg", 2.0)
        .basis("Parts/cut_list.csv against data/cost_lines.csv")
        .note(format!("{kg:.0} kg of blanks"))
}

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

/// A bought part that something cheaper does, or that the first line can leave out: planning/swaps.csv.
struct Swap {
    state: String,
    step: String,
    usd: f64, // saved, with freight and reserve
    needs: String,
    fault: Option<String>,
}

fn swaps(d: &Design) -> Vec<Swap> {
    let lines = d.rows("data/cost_lines.csv");
    (d.rows("../planning/swaps.csv").iter())
        .map(|r| {
            let (list, name) = (&r["list"], &r["name"]);
            let line = lines.iter().find(|l| list == "line" && &l["name"] == name);
            // in a cell the pieces are counted in its own list of parts
            let (old, there, factor) = if list == "line" {
                let ready = ["Bought parts of the machines", "Motors, control and wiring"].iter();
                let whole = line.is_some_and(|l| ready.clone().any(|p| *p == &l["part"]));
                let factor = if whole { first_line::READY } else { first_line::RESERVE };
                (line.map_or(f64::NAN, |l| l.f("each_USD")), line.map_or(f64::NAN, |l| l.f("quantity")), factor)
            } else {
                let prices = d.rows(&format!("{list}/inputs/prices.csv"));
                let old = prices.iter().find(|p| &p["item"] == name).map_or(f64::NAN, |p| p.f("usd"));
                let parts = d.rows(&format!("{list}/data/parts.csv"));
                let there = parts.iter().filter(|p| &p["make"] == "buy" && &p["material"] == name).count() as f64;
                (old, there, first_line::CELL)
            };
            let pieces = if r["pieces"].is_empty() { there } else { r.f("pieces") };
            let new = r.f("new_USD");
            let fault = if !["planned", "open"].contains(&&r["state"]) {
                Some("unknown state")
            } else if !(old > new && new >= 0.0) {
                Some("is not cheaper")
            } else if !(pieces > 0.0 && pieces <= there) {
                Some("more pieces than there are")
            } else if r["source"].is_empty() || &r["state"] == "open" && r["needs"].is_empty() {
                Some("no source, or nothing said about what is open")
            } else {
                None
            };
            Swap {
                state: r["state"].into(),
                step: r["step"].into(),
                usd: pieces * (old - new) * factor,
                needs: r["needs"].into(),
                fault: fault.map(|f| format!("{name}: {f}")),
            }
        })
        .collect()
}

/// The swaps of one state, those with the same words added up.
fn swapped(d: &Design, state: &'static str) -> Vec<Step> {
    let mut out: Vec<Step> = vec![];
    for s in swaps(d).into_iter().filter(|s| s.state == state) {
        match out.iter_mut().find(|o| o.what == s.step) {
            Some(o) => o.usd -= s.usd,
            None => {
                let needs = if s.needs.is_empty() { "planning/swaps.csv".into() } else { s.needs };
                out.push(Step { state, what: s.step, usd: -s.usd, needs });
            }
        }
    }
    out
}

fn swaps_right(d: &Design) -> Finding {
    let bad: Vec<String> = swaps(&first_line::first(d)).into_iter().filter_map(|s| s.fault).collect();
    none("cost.swaps", "Faults in the table of parts that something cheaper replaces", "faults", &bad, 3)
        .basis("planning/swaps.csv against data/cost_lines.csv and the part lists of the cells")
}

/// The circuits of the four cells, part by part: design/src/cellwires.py. `usd` is what they cost more than the lump sums in the prices
/// of the cells, before freight and reserve, `drives` the bought step drives among them.
struct Wiring {
    usd: f64,
    drives: f64,
}

fn wiring(d: &Design) -> Wiring {
    let parts = d.rows("Electrical/Cells/buying.csv");
    let drives = parts.iter().filter(|r| &r["part_number"] == "CL57E-4A").map(|r| r.f("quantity")).sum();
    Wiring { usd: wires(d, "Cells", ""), drives }
}

/// What cabinet, wires, computer and safety circuit of one cell cost more than the lump sums in its price, before freight and reserve.
/// "all" is what the cells of a cabinet share, "" is everything in it.
pub fn wires(d: &Design, cabinet: &str, cell: &str) -> f64 {
    let sum = |file: &str| {
        let rows = d.rows(&format!("Electrical/{cabinet}/{file}.csv"));
        rows.iter().filter(|r| cell.is_empty() || &r["cell"] == cell).map(|r| r.f("usd")).sum::<f64>()
    };
    sum("buying") - sum("replaces")
}

/// A lump sum may only be taken away as often, and at the price, as the price of its cell has it.
fn lumps_right(d: &Design) -> Finding {
    let lines = d.rows("Electrical/Cells/replaces.csv");
    let mut bad: Vec<String> = vec![];
    let mut drives = 0.0;
    for r in lines.iter() {
        let name = format!("{}: {}", &r["cell"], &r["item"]);
        if r["table"].ends_with("more.csv") || r["table"].ends_with("material.csv") {
            let there = d.rows(&r["table"]);
            let row = there.iter().find(|q| q["item"] == r["item"] && &q["how"] == "cell");
            let usd = row.map_or(0.0, |q| q.f("usd") * if q.has("pieces") { q.f("pieces") } else { 1.0 });
            if (usd - r.f("usd")).abs() > 0.02 {
                bad.push(format!("{name}: US${usd:.2} in the price of the cell"));
            }
        } else if &r["item"] == "CL57E-4A" {
            drives += r.f("pieces");
        }
    }
    // a drive that costs US$1,000 more shows how many the prices of the cells have in them
    let dear = d.with(
        "data/cost_lines.csv",
        Edit::Rows(Arc::new(|t| {
            t.iter_mut().filter(|r| &r["name"] == "CL57E-4A").for_each(|r| {
                let usd = r.f("each_USD") + 1000.0;
                r.set("each_USD", usd);
            });
        })),
    );
    let with = |d: &Design| motormaking::more(d) + milling::cost(d).0 + turning::cost(d)[0];
    let counted = (with(&dear) - with(d)) / 1000.0 / first_line::CELL;
    if (counted - drives).abs() > 0.01 {
        bad.push(format!("{drives:.0} step drives taken away, {counted:.0} in the prices of the cells"));
    }
    none("cost.cell_lumps", "Lump sums of the cells that the price does not have, or has otherwise", "lines", &bad, 3)
        .basis("Electrical/Cells/replaces.csv against the prices of the cells")
}

/// One step on the way from the line that buys everything to the line that is planned.
struct Step {
    state: &'static str, // planned: decided by the owner. proof first: decided, but a finding forbids it today. option: somebody adds it to the line. open: not decided
    what: String,
    usd: f64, // with freight and reserve. Below zero: the line gets cheaper
    needs: String,
}

/// Every cell and every board that changes the price of the parts, each from its own tables. `full` is the line of the study with all
/// its machines, `d` the line that is built.
fn steps(full: &Design, d: &Design) -> Vec<Step> {
    let ready = first_line::READY;
    let from = |file: &str, name: &str| {
        let t = d.rows(file);
        t.iter().find(|r| &r["name"] == name).map_or(f64::NAN, |r| r.f("value"))
    };
    let saves = |kind: &str| from(&format!("../electronics/{kind}/savings.csv"), "saving.first_factory_USD") * ready;
    let n22: f64 = (d.rows("Modules/N22/price.csv").iter().filter(|r| &r["group"] != "total"))
        .map(|r| r.f("USD") * if &r["group"] == "bought" { ready } else { first_line::RESERVE })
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
    let circuits = wiring(d);
    let waits = first_line::places(full, "waits");
    let less = bought(&first_line::without(full, &waits));
    let [lathe, away, material] = turning::cost(d);
    let step = |state, what: &str, usd, needs: &str| Step { state, what: what.into(), usd, needs: needs.into() };
    let mut out = vec![
        step(
            "planned",
            "Everything bought, every place of the study, no cell",
            bought(full),
            "prices of data/cost_lines.csv confirmed",
        ),
        step(
            "planned",
            &format!("{} places wait whose job a cell does, or that nothing uses", waits.len()),
            less - bought(full),
            "planning/first_line.csv: the proof of whoever takes over",
        ),
        step(
            "planned",
            &format!("{} options that only other products need are left out", first_line::places(full, "option").len()),
            bought(d) - less,
            "docs/options.md: what each one adds and costs",
        ),
        step("planned", "Motor cell, and the motors that it makes", motormaking::more(d), "trials P12 to P15"),
        step("planned", "Mill cell", milling::cost(d).0, "trials P16 to P18"),
        step("planned", "Gauge cell", gauging::cost(d).0, "trials P24 and P25"),
        step(
            "planned",
            "Lathe cell with our own linear units and screws",
            lathe + material - away,
            "trials P21 to P23",
        ),
        step(
            "planned",
            "Cabinets, wires and safety circuit of the four cells, part by part in place of lump sums",
            circuits.usd * first_line::CELL,
            "design/Electrical/Cells: an electrician reads the circuits",
        ),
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
    ];
    out.extend(swapped(d, "planned"));
    out.extend([
        step(
            "proof first",
            &format!("Step drives D4 for the other {falls}, and no more brake relays and choppers"),
            safe - saves("D4"),
            "findings F140 and F173: an axis can fall. Also F141",
        ),
        step(
            "proof first",
            &format!("Step drives D4 for the last {} drives of the cells", circuits.drives),
            circuits.drives * (ours - old) * first_line::CELL,
            "findings F140 and F173",
        ),
    ]);
    out
}

/// Options that a buyer can add, and steps that are not decided. Each one stands alone on top of the plan.
fn choices(full: &Design, d: &Design) -> Vec<Step> {
    let whole = |d: &Design| steps(full, d).iter().map(|s| s.usd).sum::<f64>();
    let [cell, lift, _] = fitting::cost(d);
    let base = whole(d);
    let names = d.rows("../planning/machines.csv");
    let mut out: Vec<Step> = (first_line::places(full, "option").into_iter())
        .map(|m| {
            let name = names.iter().find(|r| r["id"] == m).map_or(m.clone(), |r| r["name"].into());
            let more =
                steps(full, &first_line::first(&first_line::working(full, &m))).iter().map(|s| s.usd).sum::<f64>();
            Step { state: "option", what: format!("{name} ({m})"), usd: more - base, needs: "docs/options.md".into() }
        })
        .collect();
    // the first line leaves the tunnel out, and the axis cell is drawn on it
    let tunnel: f64 = swaps(d).iter().filter(|s| s.step.starts_with("The tunnel")).map(|s| s.usd).sum();
    out.push(Step {
        state: "open",
        what: "Axis cell with its tray lift, their cabinet and wires, and the tunnel it stands on".into(),
        usd: cell + lift + tunnel,
        needs: "decided for the second line. Trials P29 and P30".into(),
    });
    out.extend(swapped(d, "open"));
    out
}

/// The steps as a table, each with the price of the line after it. An open step stands alone on top of the plan.
fn plan(d: &Design) -> Vec<[String; 5]> {
    let first = first_line::first(d);
    let line = |s: &Step, sum: f64| {
        [s.state.into(), s.what.clone(), format!("{:.0}", s.usd), format!("{sum:.0}"), s.needs.clone()]
    };
    let mut sum = 0.0;
    let mut out: Vec<[String; 5]> = (steps(d, &first).iter())
        .map(|s| {
            sum += s.usd;
            line(s, sum)
        })
        .collect();
    out.extend(choices(d, &first).iter().map(|s| line(s, sum + s.usd)));
    out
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
    let all = steps(d, &first_line::first(d));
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
            "Price of the parts of the first line with four cells and all our own boards and sensors",
            crate::judge::round(today.max(whole), 0),
            "USD",
            LIMIT,
        )
        .worst(format!(
            "US${today:.0} as long as no axis that can fall may run on our step drive, US${whole:.0} once it may"
        ))
        .basis("every cell and every board from its own table, with freight and reserve. planning/price_plan.csv has the steps")
        .note("Cells: motor, mill, gauge and lathe cell. The axis cell comes with the second line (docs/decisions.md)"),
        none("cost.plan_table", "Lines of the price plan that are not up to date", "lines", &bad, 3)
            .basis("planning/price_plan.csv against the same sum worked out here. `verify price` writes it"),
    ]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = vec![
        total(d),
        cables(d),
        stage_metal(d),
        unpriced(d),
        sourced(d),
        module_pays(d),
        sensors_pay(d),
        swaps_right(d),
        lumps_right(d),
    ];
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
            assert!(f.status != Status::Fail, "{} {}", f.id, f.worst);
        }
        let mine: Vec<_> = faults::list()
            .into_iter()
            .filter(|f| ["cost.sourced", "cost.plan_table", "cost.stage_metal"].contains(&f.notices))
            .collect();
        assert_eq!(mine.len(), 9);
        for f in mine {
            let after = run(&d.with(f.table, f.change.clone()));
            let hit = after.iter().find(|r| r.id == f.notices).expect("a result with that name");
            assert_eq!(hit.status, Status::Fail, "not noticed: {}", f.name);
        }
    }
}
