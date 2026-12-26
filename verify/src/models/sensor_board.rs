//! What the small sensor boards T1 and G1 have in common: files for the board maker, lists, test stand, nest of the machine N22 and price.
//!
//! Reads the finished tables only. Shares nothing with the programs in electronics/ that made them.

use std::collections::{BTreeMap, BTreeSet};

use crate::faults::{Fault, any, every, first, is, keep, more, set, times};
use crate::judge::{Finding, Worst, least, missing, most, none};
use crate::models::gerber;
use crate::table::{Change, Design, Edit, Row, num};

pub struct Board<'a> {
    pub d: &'a Design,
    /// Name of the results, and folder below electronics/.
    pub area: &'static str,
    pub folder: &'static str,
}

/// The places that N22 keeps free, from the middle of pad 3 on the bottom of the board: body x and y to both sides, height.
const NEST: (f64, f64, f64) = (23.0, 25.0, 21.0);
/// Spot under its nozzle.
const NOZZLE: ((f64, f64), (f64, f64)) = ((-8.0, 8.0), (-1.0, 16.0));

/// "75 kOhm 0.1 %" to ohm.
pub fn ohm(what: &str) -> Option<f64> {
    let w: Vec<&str> = what.split([' ', ',']).filter(|w| !w.is_empty()).collect();
    let i = w.iter().position(|w| ["Ohm", "kOhm", "MOhm"].contains(w))?;
    let k = match w[i] {
        "Ohm" => 1.0,
        "kOhm" => 1e3,
        _ => 1e6,
    };
    Some(w[i.checked_sub(1)?].parse::<f64>().ok()? * k)
}

impl<'a> Board<'a> {
    pub fn table(&self, name: &str) -> std::sync::Arc<Vec<Row>> {
        self.d.rows(&format!("../electronics/{}/{name}.csv", self.folder))
    }

    fn id(&self, name: &str) -> String {
        format!("{}.{name}", self.area)
    }

    fn rule(&self, name: &str) -> f64 {
        let rules = self.d.rows("../electronics/rules.csv");
        rules.iter().find(|r| &r["name"] == name).unwrap_or_else(|| panic!("no rule {name}")).f("value")
    }

    /// Ohm of a resistor by its name in the circuit, from the placing list and the buying list.
    pub fn resistor(&self, name: &str) -> f64 {
        let place = self.table("made/place");
        let kind = place.iter().find(|p| p["part"].split('-').next() == Some(name));
        let kind = kind.unwrap_or_else(|| panic!("no {name} on the placing list"))["kind"].to_string();
        let parts = self.table("parts");
        let what = parts.iter().find(|r| r["kind"] == kind).unwrap_or_else(|| panic!("no {kind} bought"));
        ohm(&what["what"]).unwrap_or_else(|| panic!("no ohm in {}", &what["what"]))
    }

    /// The files for the board maker, drawn and compared with the list of nets, and the pads of the test field with both.
    fn files(&self) -> Vec<Finding> {
        let layers = ["copper_1_top", "copper_2_ground", "copper_3_supply", "copper_4_bottom"];
        let copper = gerber::read(self.d, &format!("../electronics/{}/made", self.folder), &layers, (160.0, 120.0));
        let pins = self.table("made/netlist");
        let mut nets: BTreeMap<&str, BTreeSet<usize>> = BTreeMap::new();
        let mut pieces: BTreeMap<usize, BTreeSet<&str>> = BTreeMap::new();
        let mut bad = vec![];
        for p in pins.iter() {
            let layer = if &p["side"] == "bottom" { 3 } else { 0 };
            match copper.piece(layer, p.f("x_mm"), p.f("y_mm")) {
                Some(i) => {
                    nets.entry(&p["net"]).or_default().insert(i);
                    pieces.entry(i).or_default().insert(&p["net"]);
                }
                None => bad.push(format!("no copper at {} pin {}", &p["part"], &p["pin"])),
            }
        }
        bad.extend(nets.iter().filter(|n| n.1.len() > 1).map(|n| format!("{} in {} pieces", n.0, n.1.len())));
        bad.extend(pieces.values().filter(|n| n.len() > 1).map(|n| Vec::from_iter(n.iter().copied()).join(" meets ")));
        // pads: place, and the processor that hangs on the data wire of each sensor
        let mut off = vec![];
        let field = self.table("field");
        for p in field.iter() {
            let n = p.f("pad");
            let (x, k) = if n <= 32.0 { (self.rule("field.x1"), n - 1.0) } else { (self.rule("field.x2"), n - 33.0) };
            let y = self.rule("field.y1") + k * self.rule("field.pitch");
            if (p.f("x_mm") - x).abs() > 0.011 || (p.f("y_mm") - y).abs() > 0.011 {
                off.push(format!("pad {n} is elsewhere"));
            }
        }
        let at = |pad: &str| field.iter().find(|p| &p["pad"] == pad);
        for s in self.table("panel").iter().filter(|s| !s["swdio_pad"].is_empty()) {
            let chip = format!("U3-{}", &s["sensor"]);
            let chip = if self.folder == "G1" { chip.replace("U3", "U1") } else { chip };
            let pin = pins.iter().find(|p| p["part"] == chip && &p["pin"] == "20");
            let joined = at(&s["swdio_pad"]).zip(pin).is_some_and(|(a, b)| {
                let one = copper.piece(0, a.f("x_mm"), a.f("y_mm"));
                one.is_some() && one == copper.piece(0, b.f("x_mm"), b.f("y_mm"))
            });
            if !joined {
                off.push(format!("pad {} does not reach the processor of sensor {}", &s["swdio_pad"], &s["sensor"]));
            }
        }
        vec![
            none(
                &self.id("copper_files"),
                "Nets that are cut or that touch another net in the files for the board maker",
                "faults",
                &bad,
                6,
            )
            .basis(format!(
                "four Gerber files and the holes, drawn in squares of 0.05 mm, against the {} nets of netlist.csv",
                nets.len()
            ))
            .note("Shares nothing with the program that made the files. It does not measure gaps"),
            none(
                &self.id("field"),
                "Test pads in the wrong place, or that do not reach the processor that they load",
                "pads",
                &off,
                4,
            )
            .basis("field.csv and panel.csv against rules.csv and the copper"),
        ]
    }

    /// Lists against each other and against the machines that place the parts.
    fn lists(&self) -> Vec<Finding> {
        let (parts, place, big) = (self.table("parts"), self.table("made/place"), self.table("big"));
        let panels = parts.iter().find(|r| &r["group"] == "bare").map_or(0.0, |r| r.f("quantity"));
        let mut bad = vec![];
        let mut kinds: BTreeMap<&str, f64> = BTreeMap::new();
        for p in place.iter() {
            *kinds.entry(&p["kind"]).or_default() += panels;
        }
        for r in parts.iter().filter(|r| &r["group"] == "board") {
            let n = kinds.remove(&r["kind"]).unwrap_or(0.0);
            if n != r.f("quantity") {
                bad.push(format!("{n} {} on {panels} panels, {} bought", &r["kind"], &r["quantity"]));
            }
        }
        bad.extend(kinds.keys().map(|k| format!("{k} is placed and not bought")));
        // each pin of a sensor with parts belongs to a part that is placed, and the other way round
        let on: BTreeSet<&str> = place.iter().map(|p| &p["part"]).collect();
        let pins = self.table("made/netlist");
        let all: BTreeSet<&str> = pins.iter().map(|p| &p["part"]).collect();
        bad.extend(on.iter().filter(|p| !all.contains(*p)).map(|p| format!("{p} has no net")));
        let seen: BTreeSet<&str> = big.iter().map(|p| &p["ref"]).collect();
        let late: BTreeSet<&str> = place.iter().filter(|p| &p["machine"] == "N21").map(|p| &p["part"]).collect();
        bad.extend(seen.symmetric_difference(&late).map(|p| format!("{p} is not in both lists for N21")));
        let mut loads = Worst::most();
        let mut high = vec![];
        for p in place.iter() {
            let m = &p["machine"];
            loads.see(p.f("load") / self.rule(&format!("{m}.loads")), format!("{m}: {} loads", &p["load"]));
            if !(p.f("high_mm") > 0.0 && p.f("high_mm") <= self.rule(&format!("{m}.high"))) {
                high.push(format!("{} on {m}: {} mm", &p["part"], &p["high_mm"]));
            }
        }
        let layout = self.table("made/checks");
        let gap = layout.iter().find(|r| r["what"].starts_with("smallest gap")).map(|r| r.f("value"));
        vec![
            none(&self.id("complete"), "Differences between circuit, buying list and placing lists", "faults", &bad, 4)
                .basis("netlist.csv, parts.csv, made/place.csv, big.csv, all panels of a factory"),
            most(&self.id("loads"), "Changes of reels over what is allowed", loads.value(), "x", 1.0).worst(loads.at).basis("made/place.csv against rules.csv"),
            none(&self.id("high"), "Parts that are too high for the machine that places them", "parts", &high, 4).basis("made/place.csv against rules.csv"),
            least(&self.id("gap"), "Smallest gap between two nets", gap, "mm", self.rule("gap.copper"))
                .basis("made/checks.csv against rules.csv")
                .note("Read from the program that also made the files. `copper_files` looks at the nets again by itself, nobody has measured the gaps a second time"),
        ]
    }

    /// Oven and shop.
    fn parts(&self) -> Vec<Finding> {
        let parts = self.table("parts");
        let (mut cold, mut unknown, mut empty, mut lies) = (vec![], vec![], vec![], vec![]);
        for r in parts.iter().filter(|r| &r["group"] == "board") {
            match r["oven_C"].trim().parse::<f64>() {
                Ok(t) if t < self.rule("solder.C") => cold.push(format!("{} {t} °C", &r["kind"])),
                Ok(_) => {}
                Err(_) => unknown.push(r["maker_number"].to_string()),
            }
            if r.f("stock") < r.f("quantity") {
                empty.push(format!("{}: {} of {}", &r["maker_number"], &r["stock"], &r["quantity"]));
            }
        }
        for r in self.table("big").iter().filter(|r| r["lies"].contains("NO DATA") || r["lies"].contains("first reel"))
        {
            lies.push(r["part"].to_string());
        }
        lies.sort();
        lies.dedup();
        vec![
            none(&self.id("oven_low"), "Parts that bear less than the oven gives", "kinds", &cold, 4)
                .basis("data sheets, parts.csv, 260 °C for 10 s"),
            missing(
                &self.id("oven_unknown"),
                "Do all other parts survive the oven?",
                "parts.csv, column oven_C",
                &format!("No figure was read for {}. Ask the makers, or send one board through", unknown.join(", ")),
            ),
            none(
                &self.id("stock"),
                "Kinds of parts that the shop had too few of on the day of the price",
                "kinds",
                &empty,
                4,
            )
            .basis("parts.csv"),
            missing(
                &self.id("reels"),
                "How do the parts for N21 lie in their tape?",
                "big.csv, column lies",
                &format!("{}: look at the first reel before the first panel", lies.join(", ")),
            ),
        ]
    }

    /// Money, added up once more, with the prices of the bought ones from the list of the whole factory.
    fn price(&self) -> Vec<Finding> {
        let (parts, use_, savings) = (self.table("parts"), self.table("use"), self.table("savings"));
        let lines = self.d.rows("data/cost_lines.csv");
        let sum = |f: &dyn Fn(&Row) -> bool| {
            parts.iter().filter(|r| f(r)).map(|r| r.f("quantity") * r.f("unit_USD")).sum::<f64>()
        };
        let (all, bare, work) = (sum(&|_| true), sum(&|r| &r["group"] == "bare"), sum(&|r| &r["group"] == "assembly"));
        let guess = sum(&|r| &r["basis"] == "guess");
        let mut old = 0.0;
        let mut bad = vec![];
        let names: BTreeSet<&str> = use_.iter().map(|r| &r["old"]).collect();
        for name in names {
            let Some(line) = lines.iter().find(|l| &l["name"] == name) else {
                bad.push(format!("{name} is not in the list of the factory"));
                continue;
            };
            let of = |all: bool| {
                use_.iter()
                    .filter(|r| &r["old"] == name && (all || &r["use"] == "yes"))
                    .map(|r| r.f("quantity"))
                    .sum::<f64>()
            };
            if of(true) != line.f("quantity") {
                bad.push(format!("{name}: {} places, {} bought", of(true), &line["quantity"]));
            }
            old += of(false) * line.f("each_USD");
        }
        let named = |n: &str| savings.iter().find(|r| &r["name"] == n).map_or(f64::NAN, |r| r.f("value"));
        // made here: no board house places the parts. The bare board is still bought
        let away = (named("saving.first_factory_USD") - (old - all))
            .abs()
            .max((named("saving.made_here_USD") - (old - all + work)).abs());
        vec![
            none(&self.id("places"), "Bought sensors of the design without a place in use.csv", "kinds", &bad, 4).basis("use.csv against data/cost_lines.csv"),
            least(&self.id("saving"), "Saving of the first factory", old - all, "USD", 0.0)
                .worst(format!("{old:.0} USD bought, {all:.0} USD for ours, of it {bare:.0} for bare boards and {work:.0} for a board house"))
                .basis("parts.csv added up, prices of the bought ones from data/cost_lines.csv")
                .note("Without N21, N22, tools, freight, tax and the hours of people"),
            most(&self.id("saving_sum"), "Difference between savings.csv and the sum of the lists", if away.is_nan() { None } else { Some(away) }, "USD", 1.0).basis("added up again"),
            most(&self.id("guess"), "Share of the price that is a guess", guess / all * 100.0, "%", 20.0).basis("parts.csv, column basis"),
        ]
    }

    /// Test stand: every value that is asked for exists, every program too, and a dead sensor does not pass.
    fn stand(&self) -> Vec<Finding> {
        let tests = self.table("steps");
        let loader = self.d.json(&format!("../electronics/{}/loader.json", self.folder));
        let mut bad = vec![];
        let mut asked = 0;
        for t in tests.iter() {
            let range = || (num(&t["low"]), num(&t["high"]));
            match &t["kind"] {
                "ask" => {
                    asked += 1;
                    if loader["values"][&t["what"]].as_array().is_none_or(|v| v.len() != 3) {
                        bad.push(format!("loader.json does not know {}", &t["what"]));
                    }
                    let (a, b) = range();
                    if t["low"].is_empty() || t["high"].is_empty() || a > b {
                        bad.push(format!("{}: no range", &t["what"]));
                    }
                }
                "load" if &t["what"] != "work" => {
                    let path = format!(
                        "../electronics/{}/chip/src/bin/{}.rs",
                        self.folder,
                        t["what"].trim_end_matches(".bin")
                    );
                    if !self.d.path(&path).exists() {
                        bad.push(format!("no program {}", &t["what"]));
                    }
                }
                _ => {}
            }
        }
        if asked == 0 {
            bad.push("nothing is asked".into());
        }
        let programs = self.table("programs");
        for p in programs.iter() {
            let path =
                format!("../electronics/{}/chip/src/bin/{}.rs", self.folder, p["program"].trim_end_matches(".bin"));
            if !self.d.path(&path).exists() {
                bad.push(format!("no program {}", &p["program"]));
            }
        }
        let made = programs.len() as f64;
        let wanted = self.table("savings").iter().find(|r| &r["name"] == "boards.all").map_or(0.0, |r| r.f("value"));
        if made != wanted {
            bad.push(format!("{made} sensors get a program, {wanted} are made"));
        }
        vec![
            none(&self.id("stand_sound"), "Mistakes in the lists for the test stand", "faults", &bad, 4)
                .basis("steps.csv, loader.json, programs.csv. finisher.panels looks at the card and the plans of whole panels")
                .note("It does not show which faults of a board the stand would miss"),
        ]
    }

    /// The place in the nest of N22, for every variant.
    fn nest(&self) -> Finding {
        let rows = self.table("nest");
        let mut bad = vec![];
        let variants: BTreeSet<&str> = rows.iter().map(|r| &r["variant"]).collect();
        for v in variants {
            let at = |what: &str| {
                let r = rows.iter().find(|r| &r["variant"] == v && &r["what"] == what);
                r.map(|r| [r.f("x_mm"), r.f("y_mm"), r.f("z_mm")])
            };
            let (Some(c), Some(n), Some(a), Some(b)) = (at("clamp"), at("nozzle"), at("corner_low"), at("corner_high"))
            else {
                bad.push(format!("{v}: a place is missing"));
                continue;
            };
            if c[0].hypot(c[1]) > 0.01 || !(2.0..=21.0).contains(&c[2]) {
                bad.push(format!("{v}: clamp not above pad 3"));
            }
            if !(NOZZLE.0.0..=NOZZLE.0.1).contains(&n[0]) || !(NOZZLE.1.0..=NOZZLE.1.1).contains(&n[1]) {
                bad.push(format!("{v}: nozzle"));
            }
            if a[0] < -NEST.0 || b[0] > NEST.0 || a[1] < -NEST.1 || b[1] > NEST.1 || a[2].max(b[2]) > NEST.2 {
                bad.push(format!("{v}: body"));
            }
            let beam = at("beam");
            let right = |p: [f64; 3]| (-8.0..=8.0).contains(&p[0]) && (8.0..=12.0).contains(&p[2]);
            // the lever of the nest comes from +x, so the light of a gate has to pass on the other side
            let past = |p: [f64; 3]| (-14.0..=-10.0).contains(&p[0]) && a[2] <= p[2] && p[2] <= b[2];
            if !beam.is_some_and(|p| if self.folder == "T1" { right(p) } else { past(p) }) {
                bad.push(format!("{v}: beam"));
            }
        }
        none(&self.id("nest"), "Places outside of what the nest of N22 keeps free", "places", &bad, 4)
            .basis("nest.csv. Free: body 46 x 50 x 21 mm around pad 3, clamp above pad 3, nozzle x -8 to 8 and y -1 to 16, beam of T1 at x -8 to 8 and 8 to 12 mm high, of G1 at x -14 to -10")
    }

    pub fn run(&self) -> Vec<Finding> {
        let mut out = self.files();
        out.extend(self.lists());
        out.extend(self.parts());
        out.extend(self.stand());
        out.push(self.nest());
        out.extend(self.price());
        out
    }
}

/// Plants one fault for each check above that reads a table of its own.
pub fn faults(area: &'static str, folder: &'static str) -> Vec<Fault> {
    let table = |name: &str| -> &'static str { format!("../electronics/{folder}/{name}.csv").leak() };
    let fault = |name, file: &str, change: Change, notices: &str| Fault {
        name,
        table: table(file),
        change: Edit::Rows(change),
        notices: format!("{area}.{notices}").leak(),
    };
    let board = |r: &Row| &r["group"] == "board";
    vec![
        fault(
            "a wire of the list ends at another net",
            "made/netlist",
            first(is("net", "P24"), set("net", "V33")),
            "copper_files",
        ),
        fault("a test pad beside its probe", "field", first(any, more("x_mm", 1.27)), "field"),
        fault(
            "the program goes to the sensor next door",
            "panel",
            first(|r| !r["swdio_pad"].is_empty(), more("swdio_pad", 1.0)),
            "field",
        ),
        fault("one part too few bought", "parts", first(board, more("quantity", -1.0)), "complete"),
        fault(
            "a processor is not on the placing list",
            "made/place",
            keep(|r| !r["part"].ends_with("-1") || &r["kind"] != "MCU"),
            "complete",
        ),
        fault("a large part that nobody told N21 about", "big", first(any, set("ref", "J9-9")), "complete"),
        fault("one more change of reels", "made/place", first(is("machine", "N08"), set("load", "5")), "loads"),
        fault("a part as high as a thumb", "made/place", first(is("machine", "N08"), set("high_mm", "12")), "high"),
        fault(
            "two nets too near each other",
            "made/checks",
            first(|r| r["what"].starts_with("smallest gap"), set("value", "0.1")),
            "gap",
        ),
        fault("a part that melts", "parts", first(board, set("oven_C", "240")), "oven_low"),
        fault("five pieces left in the shop", "parts", first(board, set("stock", "5")), "stock"),
        fault(
            "the stand asks for a value that nobody gives",
            "steps",
            first(is("kind", "ask"), set("what", "supply")),
            "stand_sound",
        ),
        fault(
            "a limit of the stand below the other one",
            "steps",
            first(is("kind", "ask"), set("high", "0")),
            "stand_sound",
        ),
        fault("a sensor without a program", "programs", first(any, set("program", "work.bin")), "stand_sound"),
        fault("lever beside pad 3", "nest", first(is("what", "clamp"), more("x_mm", 3.0)), "nest"),
        fault("body longer than the nest", "nest", first(is("what", "corner_high"), more("x_mm", 20.0)), "nest"),
        fault(
            "a place of the design forgotten",
            "use",
            keep(|r| r.f("quantity") != 1.0 || &r["machine"] != "E-Drive" && &r["machine"] != "H-Turning"),
            "places",
        ),
        fault("parts five times as dear", "parts", every(times("unit_USD", 5.0)), "saving"),
        fault(
            "a sum that nobody added up again",
            "savings",
            first(is("name", "saving.made_here_USD"), times("value", 1.1)),
            "saving_sum",
        ),
        fault("all prices guessed", "parts", every(set("basis", "guess")), "guess"),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn resistors_are_read_as_people_write_them() {
        assert_eq!(
            (ohm("thin film resistor 0603, 75 kOhm 0.1 % 25 ppm"), ohm("resistor 0402, 9.1 Ohm 1 %")),
            (Some(75e3), Some(9.1))
        );
        assert_eq!((ohm("10 kOhm NTC 1 %, B 3380"), ohm("Schottky diode 40 V 1 A")), (Some(10e3), None));
    }
}
