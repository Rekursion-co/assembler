//! Checks that the metal switch I1, the force button F1 and the calibrator C1 share: the lists, the copper in the files for the board maker, the prices, the nest.

use std::collections::{BTreeMap, BTreeSet};
use std::sync::Mutex;

use super::gerber;
use crate::faults::{Fault, every, first, is, keep, more, set, times};
use crate::judge::{Finding, Worst, missing, most, none};
use crate::table::{Change, Design, Edit, Row};

/// One board: folder, area of its results, what it saves the place of.
pub struct Panel {
    pub name: &'static str,
    pub area: &'static str,
    pub old: &'static [&'static str],
}

const LAYERS: [&str; 4] = ["copper_1_top", "copper_2_ground", "copper_3_supply", "copper_4_bottom"];
const SIZE: (f64, f64) = (160.0, 120.0);

fn number(net: &str) -> &str {
    net.rsplit_once('_').map_or("", |p| p.1)
}

impl Panel {
    fn path(&self, file: &str) -> String {
        format!("../electronics/{}/{file}", self.name)
    }

    fn id(&self, what: &str) -> String {
        format!("{}.{what}", self.area)
    }

    fn pieces(&self, d: &Design) -> Vec<(f64, f64, f64)> {
        let t = d.rows_if(&self.path("places.csv"));
        t.map_or(vec![(0.0, 0.0, 0.0)], |t| t.iter().map(|r| (r.f("x_mm"), r.f("y_mm"), r.f("turn_deg"))).collect())
    }

    /// Lists of parts, placing list and list of nets have to tell the same story.
    fn lists(&self, d: &Design) -> Vec<Finding> {
        let (parts, place) = (d.rows(&self.path("parts.csv")), d.rows(&self.path("made/place.csv")));
        let (nets, lanes) = (d.rows(&self.path("made/netlist.csv")), d.rows(&self.path("big.csv")));
        let n = self.pieces(d).len();
        let mut wrong = vec![];
        let mut count: BTreeMap<&str, usize> = BTreeMap::new();
        for p in place.iter() {
            *count.entry(&p["kind"]).or_default() += 1;
        }
        let on_board: Vec<&Row> = parts.iter().filter(|r| &r["group"] == "board").collect();
        for r in &on_board {
            let have = count.remove(&r["kind"]).unwrap_or(0);
            if have as f64 != r.f("quantity") * n as f64 || r["refs"].split_whitespace().count() * n != have {
                wrong.push(format!("{}: {} on each of {n}, {have} drawn", &r["kind"], &r["quantity"]));
            }
        }
        // the cap of F1 is not bought ready, it stands in the list as blank and milling
        wrong.extend(count.keys().filter(|k| **k != "CAP").map(|k| format!("{k} is not in the list")));
        let drawn: BTreeSet<&str> = nets.iter().map(|r| &r["part"]).collect();
        let lost = |p: &&Row| !drawn.contains(&p["part"]) && &p["kind"] != "CAP";
        wrong.extend(place.iter().filter(lost).map(|p| format!("{} hangs on no net", &p["part"])));
        for p in place.iter().filter(|p| &p["machine"] == "N21") {
            let at = lanes.iter().find(|r| r["ref"] == p["part"]);
            if at.is_none_or(|r| (r.f("x_mm") - p.f("x_mm")).hypot(r.f("y_mm") - p.f("y_mm")) > 0.05) {
                wrong.push(format!("{} is not at its place in big.csv", &p["part"]));
            }
        }
        // XA and XB are the second ends of the coils, which have no pads
        let mut pads: BTreeMap<&str, usize> = BTreeMap::new();
        nets.iter().for_each(|r| *pads.entry(&r["net"]).or_default() += 1);
        let single: Vec<String> = pads
            .iter()
            .filter(|(k, n)| **n < 2 && !k.starts_with("XA_") && !k.starts_with("XB_"))
            .map(|(k, _)| k.to_string())
            .collect();
        let few: Vec<String> =
            on_board.iter().filter(|r| &r["stock_enough"] != "yes").map(|r| r["kind"].to_string()).collect();
        let cool = |r: &&&Row| r["oven_C"].trim().parse::<f64>().is_ok_and(|c| c < 260.0);
        let weak: Vec<String> = on_board.iter().filter(cool).map(|r| r["kind"].to_string()).collect();
        let dark = on_board.iter().filter(|r| r["oven_C"].trim().parse::<f64>().is_err()).count();
        let place_file = self.path("made/place.csv").replace("../", "");
        let mut out = vec![
            none(
                &self.id("lists"),
                "Differences between parts list, drawing, nets and the list for N21",
                "lines",
                &wrong,
                5,
            )
            .basis(format!("parts.csv, {place_file}, made/netlist.csv, big.csv")),
            none(&self.id("single_pads"), "Nets with only one pad", "nets", &single, 6).basis("made/netlist.csv"),
            none(
                &self.id("stock"),
                "Kinds of parts that the shop had too few of on the day of the price",
                "kinds",
                &few,
                6,
            )
            .basis("parts.csv, page of the shop on the day in the list"),
            none(&self.id("oven_low"), "Kinds of parts that do not stand 260 °C for 10 s", "kinds", &weak, 6)
                .basis("solder.C in electronics/rules.csv, J-STD-020"),
        ];
        if dark > 0 {
            out.push(missing(
                &self.id("oven_unknown"),
                "Do all other parts survive the oven?",
                "parts.csv, column oven_C",
                &format!(
                    "nobody looked up the figure of {dark} kinds. All are parts for soldering in an oven without lead"
                ),
            ));
        }
        out
    }

    /// The files for the board maker, drawn again: no net cut, no two nets joined, and every coil closed.
    fn copper(&self, d: &Design) -> Vec<Finding> {
        let copper = gerber::read(d, &self.path("made"), &LAYERS, SIZE);
        let pins = d.rows(&self.path("made/netlist.csv"));
        let coils = d.exists(&self.path("coil.csv"));
        let mut nets: BTreeMap<String, BTreeSet<usize>> = BTreeMap::new();
        let mut pieces: BTreeMap<usize, BTreeSet<String>> = BTreeMap::new();
        let mut bad = vec![];
        for p in pins.iter() {
            // the ends of a coil are three nets in the list and one piece of copper
            let one = |n: &str| if coils && ["XI", "XA", "XB"].contains(&n) { "XI".to_string() } else { n.to_string() };
            let net =
                p["net"].rsplit_once('_').map_or_else(|| p["net"].to_string(), |(n, k)| format!("{}_{k}", one(n)));
            let layer = if p["part"].starts_with('N') { 3 } else { 0 };
            match copper.piece(layer, p.f("x_mm"), p.f("y_mm")) {
                Some(i) => {
                    nets.entry(net.clone()).or_default().insert(i);
                    pieces.entry(i).or_default().insert(net);
                }
                None => bad.push(format!("no copper at {} pin {}", &p["part"], &p["pin"])),
            }
        }
        bad.extend(nets.iter().filter(|n| n.1.len() > 1).map(|n| format!("{} in {} pieces", n.0, n.1.len())));
        bad.extend(pieces.values().filter(|n| n.len() > 1).map(|n| Vec::from_iter(n.iter().cloned()).join(" meets ")));
        let mut out = vec![
            none(
                &self.id("copper_files"),
                "Nets that are cut or that touch another net in the files for the board maker",
                "faults",
                &bad,
                5,
            )
            .basis(format!("four Gerber files and the holes, drawn in squares of 0.05 mm, against {} nets", nets.len()))
            .note("Shares nothing with the program that made the files. It does not measure gaps"),
        ];
        if !coils {
            return out;
        }
        // on a ray from the middle every turn of a coil is one crossing
        let mut worst = Worst::most();
        let list = d.rows(&self.path("coil.csv"));
        for (i, (x, y, turn)) in self.pieces(d).into_iter().enumerate() {
            let cy = if self.area == "metal_switch" { 12.0 } else { 15.0 };
            for (k, r) in list.iter().enumerate() {
                let layer = r.f("layer") as usize - 1;
                let (from, turns, pitch) = (r.f("inner_mm"), r.f("turns"), r.f("pitch_mm"));
                for deg in [20.0f64, 65.0, 155.0] {
                    let (s, c) = deg.to_radians().sin_cos();
                    let sign = if turn == 0.0 { 1.0 } else { -1.0 };
                    let mut runs = 0;
                    let mut was = false;
                    for q in 0..((turns * pitch + 0.1) / 0.01) as usize {
                        let q = from - 0.15 + q as f64 * 0.01;
                        let on = copper.piece(layer, x + sign * q * c, y + sign * (cy + q * s)).is_some();
                        runs += usize::from(on && !was);
                        was = on;
                    }
                    worst.see(
                        (runs as f64 - turns).abs(),
                        format!("coil {} layer {}, piece {}: {runs} turns", &list[k]["coil"], &r["layer"], i + 1),
                    );
                }
            }
        }
        out.push(
            most(
                &self.id("coil_files"),
                "Turns of a coil in these files too many or too few",
                worst.value(),
                "turns",
                0.0,
            )
            .worst(worst.at)
            .basis("three rays through each coil of each piece, coil.csv"),
        );
        out
    }

    fn price(&self, d: &Design) -> Vec<Finding> {
        let parts = d.rows(&self.path("parts.csv"));
        let sum = |g: &[&str]| -> f64 {
            parts.iter().filter(|r| g.contains(&&r["group"])).map(|r| r.f("quantity") * r.f("unit_USD")).sum()
        };
        let whole = sum(&["board", "bare", "assembly", "side", "milling"]);
        let here = sum(&["board", "bare", "side"]);
        let guess: f64 =
            parts.iter().filter(|r| &r["basis"] == "guess").map(|r| r.f("quantity") * r.f("unit_USD")).sum();
        let (table, save) = if self.old.is_empty() { ("price.csv", false) } else { ("savings.csv", true) };
        let list = d.rows(&self.path(table));
        let named = |n: &str| list.iter().find(|r| &r["name"] == n).map_or(f64::NAN, |r| r.f("value"));
        let mut off = (named("board.each_USD") - whole).abs().max((named("board.each_here_USD") - here).abs());
        let mut out = vec![];
        if save {
            let bought: f64 = (d.rows("data/cost_lines.csv").iter())
                .filter(|r| self.old.contains(&&r["name"]))
                .map(|r| r.f("quantity") * r.f("each_USD"))
                .sum();
            let need: f64 = (d.rows("data/cost_lines.csv").iter())
                .filter(|r| self.old.contains(&&r["name"]))
                .map(|r| r.f("quantity"))
                .sum();
            let per = self.pieces(d).len() as f64;
            let all = (need / per).ceil() * per;
            off = off
                .max((named("saving.first_factory_USD") - (bought - all * whole)).abs())
                .max((named("saving.made_here_USD") - (bought - all * here)).abs())
                .max((named("boards.factory") - need).abs())
                .max((named("boards.all") - all).abs());
            out.push(
                most(&self.id("cheaper"), "One sensor from a board house against the bought ones", whole * all / need, "USD", bought / need)
                    .basis("parts.csv with the spare pieces of the last panel, data/cost_lines.csv. Cable for the way to the module is not in it"),
            );
        }
        out.push(
            most(
                &self.id("price_right"),
                "Error of its table of money against the sums worked out here",
                off,
                "USD",
                0.5,
            )
            .basis(format!("{table} against quantity x price of parts.csv and data/cost_lines.csv")),
        );
        out.push(
            most(
                &self.id("price_guess"),
                "Share of the price from a board house that is a guess",
                guess / whole * 100.0,
                "%",
                10.0,
            )
            .basis("parts.csv, column basis"),
        );
        out
    }

    /// Test pads: N21 finds each net of field.csv at its pad.
    fn field(&self, d: &Design) -> Finding {
        let nets = d.rows(&self.path("made/netlist.csv"));
        let bad: Vec<String> = (d.rows(&self.path("field.csv")).iter())
            .filter(|r| !r["net"].is_empty())
            .filter(|r| {
                let pad = format!("TP{}", &r["pad"]);
                !nets.iter().any(|n| {
                    n["part"] == *pad
                        && n["net"] == r["net"]
                        && (n.f("x_mm") - r.f("x_mm")).abs() + (n.f("y_mm") - r.f("y_mm")).abs() < 0.02
                })
            })
            .map(|r| format!("pad {} {}", &r["pad"], &r["net"]))
            .collect();
        none(&self.id("field"), "Test pads of field.csv that are not there on the board", "pads", &bad, 5)
            .basis("field.csv against made/netlist.csv")
    }

    pub fn run(&self, d: &Design) -> Vec<Finding> {
        let mut out = self.lists(d);
        out.extend(self.copper(d));
        out.extend(self.price(d));
        out.push(self.field(d));
        out
    }
}

/// Every place where such a sensor is bought today has its line in fit.csv.
pub fn places(d: &Design, area: &str, name: &str, old: &[&str]) -> Finding {
    let fit = d.rows(&format!("../electronics/{name}/fit.csv"));
    let holders = d.rows("Holders/holders.csv");
    let lines = d.rows("data/cost_lines.csv");
    let mut bad = vec![];
    for o in old {
        let listed: f64 = fit.iter().filter(|r| &r["bought"] == *o).map(|r| r.f("quantity")).sum();
        let bought: f64 = lines.iter().filter(|r| &r["name"] == *o).map(|r| r.f("quantity")).sum();
        if listed != bought {
            bad.push(format!("{o}: {listed} in fit.csv, {bought} bought"));
        }
    }
    for r in fit.iter().filter(|r| !r["holder"].is_empty()) {
        if !holders.iter().any(|h| {
            h["no"] == r["holder"]
                && h["machine"] == r["machine"]
                && h["part_number"].starts_with(r["bought"].trim_end_matches(" 1M"))
        }) {
            bad.push(format!("{} is not the holder of {} on {}", &r["holder"], &r["item"], &r["machine"]));
        }
    }
    none(
        &format!("{area}.places"),
        "Places of the bought sensors that fit.csv forgets or gets wrong",
        "places",
        &bad,
        5,
    )
    .basis(format!("electronics/{name}/fit.csv against data/cost_lines.csv and Holders/holders.csv"))
}

/// What the nest of N22 reaches: sizes from the talk with its designer, in mm from the middle of pad 3 on the bottom of the board.
pub fn nest(d: &Design, area: &str, name: &str) -> Finding {
    let t = d.rows(&format!("../electronics/{name}/nest.csv"));
    let kinds: BTreeSet<&str> = t.iter().map(|r| &r["variant"]).collect();
    let mut bad = vec![];
    for k in kinds {
        let at = |w: &str| {
            t.iter().find(|r| &r["variant"] == k && &r["what"] == w).map(|r| [r.f("x_mm"), r.f("y_mm"), r.f("z_mm")])
        };
        let mut ask = |what: &str, right: &dyn Fn([f64; 3]) -> bool| {
            if !at(what).is_some_and(right) {
                bad.push(format!("{k} {what}"));
            }
        };
        ask("clamp", &|p| p[0] == 0.0 && p[1] == 0.0 && (2.0..=21.0).contains(&p[2]));
        ask("middle", &|p| p[0] == 0.0 && (10.0..=16.0).contains(&p[1]));
        ask("nozzle", &|p| p[0].abs() <= 8.0 && (-1.0..=16.0).contains(&p[1]));
        ask("corner_low", &|p| p[0] >= -23.0 && p[1] >= -25.0);
        ask("corner_high", &|p| p[0] <= 23.0 && p[1] <= 25.0);
    }
    none(&format!("{area}.nest"), "Places of nest.csv outside of what the nest of N22 reaches", "places", &bad, 6)
        .basis("lever over pad 3, press at x = 0 and y = 10 to 16, nozzle at y = -1 to 16, body within 46 x 50 mm")
}

/// Pin numbers and pads are the same for all sensors: pitch 2.54 mm, supply, 0 V, output, calibration.
pub fn pads(d: &Design, area: &str, name: &str) -> Finding {
    let pins = d.rows(&format!("../electronics/{name}/made/netlist.csv"));
    let t = d.rows(&format!("../electronics/{name}/places.csv"));
    let mut bad = vec![];
    for r in t.iter() {
        let k = &r["piece"];
        let sign = if r.f("turn_deg") == 0.0 { 1.0 } else { -1.0 };
        for (i, net) in ["VIN", "GND", "OUT", "CAL"].iter().enumerate() {
            let x = r.f("x_mm") + sign * (i as f64 - 2.0) * 2.54;
            let there = pins.iter().any(|p| {
                p["part"] == *format!("N{}_{k}", i + 1)
                    && (p["net"].starts_with(net) || ["24V", "5V"].contains(&&p["net"]) && i == 0)
                    && (number(&p["net"]) == k || i < 2)
                    && (p.f("x_mm") - x).abs() + (p.f("y_mm") - r.f("y_mm")).abs() < 0.02
            });
            if !there {
                bad.push(format!("piece {k} pad {}", i + 1));
            }
        }
    }
    none(&format!("{area}.pads"), "Contacts of the nest that are not at their place", "pads", &bad, 6)
        .basis("electronics/sensors.md: pitch 2.54 mm, 1 supply, 2 0 V, 3 output, 4 calibration, on the bottom")
}

/// Results that are slow to work out, once for the same content of the tables. `tables`: path and the columns that count, none for all.
pub fn remember(
    d: &Design,
    tables: &[(&str, &[&str])],
    more: &str,
    work: impl FnOnce() -> Vec<Finding>,
) -> Vec<Finding> {
    static KNOWN: Mutex<BTreeMap<String, Vec<Finding>>> = Mutex::new(BTreeMap::new());
    let mut key = more.to_string();
    for (path, columns) in tables {
        key += path;
        for r in d.rows(path).iter() {
            if columns.is_empty() {
                key += &r.cells().join(",");
            }
            columns.iter().for_each(|c| key = format!("{key},{}", &r[*c]));
        }
    }
    if let Some(f) = KNOWN.lock().unwrap().get(&key) {
        return f.clone();
    }
    let found = work();
    KNOWN.lock().unwrap().insert(key, found.clone());
    found
}

/// A name that stays for the whole run.
fn stay(text: String) -> &'static str {
    Box::leak(text.into_boxed_str())
}

/// Plants faults in the tables of one board. Its own faults follow in its model.
pub struct Planter {
    name: &'static str,
    area: &'static str,
    pub all: Vec<Fault>,
}

impl Planter {
    pub fn new(name: &'static str, area: &'static str) -> Planter {
        Planter { name, area, all: vec![] }
    }

    /// `table`: a file of this board, or a path below design/ with a stroke.
    pub fn plant(&mut self, name: &str, table: &str, change: Change, notices: &str) {
        let path = if table.contains('/') && !table.starts_with("made/") {
            table.to_string()
        } else {
            format!("../electronics/{}/{table}", self.name)
        };
        self.all.push(Fault {
            name: stay(format!("{}: {name}", self.name)),
            table: stay(path),
            change: Edit::Rows(change),
            notices: stay(format!("{}.{notices}", self.area)),
        });
    }

    /// Faults that every board of this kind can have.
    pub fn shared(&mut self, sensor: bool) {
        let named = |r: &Row| !r["net"].is_empty();
        self.plant(
            "one part more in the list than on the board",
            "parts.csv",
            first(is("group", "board"), more("quantity", 1.0)),
            "lists",
        );
        self.plant("a pin that hangs on nothing", "made/netlist.csv", first(named, set("net", "LOST")), "single_pads");
        self.plant(
            "a pin on the copper of another net",
            "made/netlist.csv",
            first(is("net", "GND"), set("net", "WRONG")),
            "copper_files",
        );
        self.plant(
            "a kind that the shop has not enough of",
            "parts.csv",
            first(is("group", "board"), set("stock_enough", "no")),
            "stock",
        );
        self.plant("a part for 245 °C", "parts.csv", first(is("group", "board"), set("oven_C", "245")), "oven_low");
        self.plant("a test pad with another net", "field.csv", first(named, set("net", "WRONG")), "field");
        let money = if sensor { "savings.csv" } else { "price.csv" };
        self.plant(
            "an old price of the board",
            money,
            first(is("name", "board.each_USD"), times("value", 0.8)),
            "price_right",
        );
        if sensor {
            self.plant(
                "one turn less in the copper than in the table",
                "coil.csv",
                first(|_| true, more("turns", 1.0)),
                "coil_files",
            );
            self.plant("parts five times dearer", "parts.csv", every(times("unit_USD", 5.0)), "cheaper");
            self.plant("a place of the bought sensor forgotten", "fit.csv", keep(|r| &r["quantity"] != "1"), "places");
            self.plant("a sensor beside the press", "nest.csv", first(is("what", "middle"), set("y_mm", "20")), "nest");
            self.plant("contacts half a millimetre off", "places.csv", first(|_| true, more("x_mm", 0.5)), "pads");
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::judge::Status;
    use crate::models;

    /// `verify faults` does the same for all models. This is for work on these three.
    #[test]
    #[ignore = "takes some minutes"]
    fn faults_of_our_sensors_are_noticed() {
        let d = Design::here();
        let mut all = models::metal_switch::faults();
        all.extend(models::calibrator::faults());
        all.extend(models::force_button::faults());
        let sound = models::run(&d, &["metal_switch", "calibrator", "force_button"].map(String::from));
        let next = std::sync::atomic::AtomicUsize::new(0);
        let missed = Mutex::new(vec![]);
        std::thread::scope(|s| {
            for _ in 0..3 {
                s.spawn(|| {
                    while let Some(f) = all.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed)) {
                        let start = std::time::Instant::now();
                        let before = sound.iter().find(|r| r.id == f.notices).map(|r| r.status);
                        let after = models::area_of(f.notices)(&d.with(f.table, f.change.clone()));
                        let after = after.iter().find(|r| r.id == f.notices).expect("a result with that name");
                        let good = before != Some(Status::Fail) && after.status == Status::Fail;
                        println!(
                            "{} {:.0} s | {} | {}",
                            if good { "ok    " } else { "MISSED" },
                            start.elapsed().as_secs_f64(),
                            f.name,
                            after.line()
                        );
                        if !good {
                            missed.lock().unwrap().push(f.name);
                        }
                    }
                });
            }
        });
        assert!(missed.lock().unwrap().is_empty(), "nobody notices: {missed:?}");
    }
}
