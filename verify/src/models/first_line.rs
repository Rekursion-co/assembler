//! The first line: which machines wait, who does their job, and what the price list loses with them.
//!
//! planning/first_line.csv names every machine. Here each one is priced out of its own tables, so nothing leaves the list that the
//! machine does not use. What only the shared lists know stays in the price: clips, cabinets, supplies, the frame, the guard.

use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;

use crate::judge::{Finding, least, most, none};
use crate::table::{Design, Edit, Row, found, num, numbers, re};

const TABLE: &str = "../planning/first_line.csv";
const SENSORS: &str = "../planning/first_sensors.csv"; // ours, bought or none, for each place of our own sensors in the first line
const LINES: &str = "data/cost_lines.csv";
/// Reserve of 20 % on everything. Freight and duty of 9 % (planning/freight.csv) and spares of 5 % on what comes ready-made.
pub const RESERVE: f64 = 1.2;
const FREIGHT: f64 = 9.0;
const SPARES: f64 = 5.0;
pub const READY: f64 = RESERVE * (1.0 + (FREIGHT + SPARES) / 100.0);
/// The same for a cell of our own, where three quarters of the money go to parts that come ready-made.
pub const CELL: f64 = RESERVE * (1.0 + 0.75 * (FREIGHT + SPARES) / 100.0);
/// Docks of the full line, and how many hang on one control rail.
const DOCKS: f64 = 32.0;
const GROUP: f64 = 8.0;

/// Control modules as the wiring calls them, and as the price list does.
const MODULES: [(&str, &str); 12] = [
    ("DIO8", "26244"),
    ("AI8", "25821"),
    ("AO8", "26211"),
    ("RL8", "Modbus RTU Relay (D)"),
    ("RL16", "Modbus RTU Relay 16CH"),
    ("BUS", "RS485 terminal block"),
    ("FEED2", "feed terminal pair, 24 V lamp"),
    ("LC3", "4-channel load cell transmitter, RS485"),
    ("ENC2", "2-channel pulse counter, RS485"),
    ("NET8", "unmanaged 8 port switch, 24 V"),
    ("TC1", "temperature controller 48x48, 24 V, RS485"),
    ("PSU5", "DDR-15G-5"),
];

/// Cable that is bought over cable that is planned, and area that is anodised over the area of the list.
const SPARE: f64 = 1.1;
const ANODISE: f64 = 1.07;
/// Share of the extraction that hangs on one hood: a gate of 16.50 AUD and an eleventh of 45 m of hose at 17.27, of 1,684. They stand in the row Extraction of design/inputs/prices.csv.
const HOOD: f64 = (16.50 + 45.0 / 11.0 * 17.27) / 1684.0;
/// Brackets and made parts of the stages: how their lines begin in the price list, and what the saw takes on top of their blanks.
pub const STAGES: &str = "brackets and made parts of the stages";
pub const SAWN: f64 = 1.08;
/// Own circuit boards that only one machine has, design/Boards. The same list stands in design/src/first_order.py, BARE.
const BOARDS: [(&str, &str); 10] = [
    ("A-Lead-comb", "A-Lead-comb-receiver"),
    ("C-Dry-pattern-bench", "AS5600-14"),
    ("C-Forge-verification", "C-Forge-golden-bridge"),
    ("C-Offline-controls", "C-Offline-spring-connector"),
    ("C-Passive-scanner", "C-Passive-reference-bank"),
    ("C-Receiver-adapter", "C-Receiver-contact-0"),
    ("C-Receiver-adapter", "C-Receiver-contact-1"),
    ("C-Receiver-adapter", "C-Receiver-interposer"),
    ("E-Conversion", "LED-bar-45"),
    ("S-Utility-witness", "S-Utility-reader"),
];

type Use = BTreeMap<String, f64>;

/// The places of the table with one of these states.
pub fn places(d: &Design, state: &str) -> BTreeSet<String> {
    d.rows(TABLE).iter().filter(|r| &r["state"] == state).map(|r| r["place"].into()).collect()
}

/// Every place that the first line is built without: what waits, and the options that nobody has asked for yet.
pub fn away(d: &Design) -> BTreeSet<String> {
    let mut all = places(d, "waits");
    all.extend(places(d, "option"));
    all
}

/// Is this line one that comes ready-made? Freight, duty and spares are counted on those only.
fn ready(line: &Row) -> bool {
    ["Bought parts of the machines", "Motors, control and wiring"].contains(&&line["part"])
}

/// How the price list calls a piece of metal, and what is bought more than the part weighs. Same rule as in the price list.
fn metal(grade: &str, size: &[f64]) -> (String, f64) {
    let mut s: Vec<f64> = size.iter().take(3).copied().collect();
    s.sort_by(f64::total_cmp);
    s.resize(3, 0.0);
    if !grade.starts_with("EN AW") {
        return (grade.into(), 1.25);
    }
    let plate = s[1] > 40.0 && (s[0] <= 25.0 || s[0] <= 35.0 && s[1] > 250.0);
    if plate { ("aluminium cut to size".into(), 1.08) } else { ("aluminium bar".into(), 1.25) }
}

fn figures(size: &str) -> Vec<f64> {
    re(r"[\d.]+").find_iter(size).map(|m| num(m.as_str())).collect()
}

/// What every machine takes of every line of the price list, in the order of that list.
fn uses(d: &Design) -> Vec<Use> {
    let lines = d.rows(LINES);
    let mut out: Vec<Use> = vec![Use::new(); lines.len()];
    let mut known: BTreeMap<(&str, &str), usize> = BTreeMap::new();
    for (i, l) in lines.iter().enumerate() {
        // bars stand on several lines. The one by weight belongs to the machines
        if &l["group"] != "material" || l["what"].contains("net weight") || l["what"].starts_with("screws") {
            known.entry((&l["group"], &l["name"])).or_insert(i);
        }
        if l["what"].starts_with(STAGES) {
            known.insert(("stages", &l["name"]), i);
        }
    }
    let mut take = |group: &str, name: &str, place: &str, n: f64| {
        if let Some(&i) = known.get(&(group, name)).filter(|_| n != 0.0) {
            // the docks are 32 times the same machine. One group of them can wait
            let (rest, less) = if place == "N02" { (DOCKS - GROUP, GROUP) } else { (1.0, 0.0) };
            *out[i].entry(place.into()).or_default() += n * rest;
            if less > 0.0 {
                *out[i].entry("N02-D".into()).or_default() += n * less;
            }
        }
    };

    // bought parts. Ball screws stand in the list with their length, so they come from their own table
    for f in ["Parts/choice.csv", "Parts/mechanics.csv"] {
        for r in d.rows(f).iter().filter(|r| !r["part_number"].is_empty()) {
            let bar = r["part_number"].starts_with("CALB-") || &r["machine"] == "N05" && r.get("role") == Some("rack");
            if !bar {
                take("order", &r["part_number"], &r["machine"], r.f("quantity"));
            }
        }
    }
    // racks are cut from bars: "cut here: 459 N09/Y1 + 34 N15/Z4 | 90 N03/Z2"
    for l in lines.iter().filter(|l| l["what"].starts_with("cut here: ")) {
        let cuts: Vec<(f64, String)> =
            re(r"(\d+) ([A-Za-z0-9-]+)/").captures_iter(&l["what"]).map(|c| (num(&c[1]), c[2].to_string())).collect();
        let all: f64 = cuts.iter().map(|c| c.0).sum();
        cuts.iter().for_each(|(mm, m)| take("order", &l["name"], m, l.f("quantity") * mm / all));
    }
    let screw = |no: &str| lines.iter().find(|l| l["what"].contains("ball_screws") && l["what"].contains(no));
    for r in d.rows("Stages/ball_screws.csv").iter() {
        let long = lines.iter().find(|l| l["name"].starts_with(&format!("{}-L100", &r["part_number"])));
        if let Some(l) = screw(&r["no"]).or(long) {
            let all: Vec<&str> = r["used_for"].split("; ").collect();
            for one in &all {
                let place = one.split('/').next().unwrap_or("");
                take("order", &l["name"], place, r.f("pieces") / all.len() as f64);
            }
        }
    }

    // motors with their cables, drives and switches
    let mut drives: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    for r in d.rows("Electrical/drives.csv").iter() {
        let (m, brake) = (&r["machine"], &r["brake"] == "yes");
        let kit = if &r["kit"] == "57 mm 2 Nm" && brake { "57 mm 2 Nm with brake" } else { &r["kit"] };
        take("control", kit, m, 1.0);
        let kind = if r["motor"].starts_with("A6") { "A6" } else { "CS" };
        let long = r.f("cable_m");
        take("control", &format!("{kind}-{long}M{}", if brake { "B" } else { "" }), m, 1.0);
        if let Some((one, _)) = r["drive"].rsplit_once('.').filter(|_| kind == "CS") {
            drives.entry(one.into()).or_default().insert(m.into());
        }
    }
    // a drive has four axes. It waits only if all its machines wait, so it gets their names together
    for who in drives.values() {
        take("control", "CL57E-4A", &who.iter().map(String::as_str).collect::<Vec<_>>().join(" "), 1.0);
    }
    // with a lever, with a pin, or a sensor for an axis that turns fast
    for r in d.rows("Electrical/home_switches.csv").iter() {
        take("control", &r["switch"], r["axis"].split('/').next().unwrap_or(""), 1.0);
    }
    for r in d.rows("Electrical/vacuum.csv").iter() {
        let pumps = found(r"^(\d+) x", &r["pump"]).map_or(1.0, |n| num(&n));
        take("control", "24 V vacuum pump 3-6 L/min", &r["machine"], pumps);
        for part in ["VT307V-5G1-01", "AKH06-00", "PSE541-M5", "vacuum tank 0.3 L"] {
            take("control", part, &r["machine"], 1.0);
        }
    }

    // control rails and cables. The docks have four rails, not one for each dock
    let rail = |m: &str, f: &str| match found(r"_([A-D])\.csv$", f) {
        Some(g) if g == "D" => "N02-D".to_string(),
        Some(_) => "N02 rails".into(),
        None => m.to_string(),
    };
    for (m, f) in d.of_machines(r"^terminals.*\.csv$") {
        let place = rail(&m, &f);
        let slots: BTreeSet<(String, String)> =
            d.rows(&f).iter().map(|r| (r["slot"].into(), r["terminal"].into())).collect();
        for (_, t) in &slots {
            let short = t.split(' ').next().unwrap_or("");
            let mut name = MODULES.iter().find(|k| k.0 == short).map_or(t.as_str(), |k| k.1);
            // a rail with a feed of its own for the controller takes the type for 230 V
            let cores = d.rows(&f.replace("terminals", "cores"));
            if short == "TC1" && cores.iter().any(|r| &r["device_terminal"] == "P-C1:L") {
                name = "temperature controller 48x48, RS485";
            }
            take("control", name, &place, 1.0);
        }
        take("central", "Rails, ducts, terminals, labels", &place, 1.0);
    }
    for (m, f) in d.of_machines(r"^cores.*\.csv$") {
        let place = rail(&m, &f);
        let t = d.rows(&f);
        for (volts, name) in [("12V", "DDR-60G-12"), ("5V", "DDR-15G-5")] {
            if t.iter().any(|r| r["rail_terminal"].trim_end_matches('+') == volts) {
                take("control", name, &place, 1.0);
            }
        }
    }
    for (m, f) in d.of_machines(r"^wires.*\.csv$") {
        let place = rail(&m, &f);
        for r in d.rows(&f).iter().filter(|r| r.f("length_m") > 0.0) {
            let start = format!("{} {} x", &r["cable"], &r["cores"]);
            if let Some(l) = lines.iter().find(|l| &l["group"] == "control" && l["name"].starts_with(&start)) {
                take("control", &l["name"], &place, r.f("length_m") * 1.1);
            }
        }
    }
    for r in d.rows("Parts/choice.csv").iter().filter(|r| &r["part_number"] == "IMX335-USB") {
        take("control", "USB cable 3 m, thin", &r["machine"], r.f("quantity"));
    }

    // metal by weight
    let mut grade: BTreeMap<(String, String), String> = BTreeMap::new();
    for (m, f) in d.of_machines(r"^parts\.csv$") {
        for r in d.rows(&f).iter() {
            grade.insert((m.clone(), r["no"].into()), r["grade"].into());
            if !["BUY", "UNIT"].contains(&&r["make"]) {
                let (name, more) = metal(&r["grade"], &figures(&r["size"]));
                take("material", &name, &m, r.f("kg") * more);
            }
        }
    }
    for r in d.rows("Parts/weld_pieces.csv").iter() {
        let [raw, done] = ["blank", "finished"].map(|k| numbers(&r[k], &['x', ' ']));
        let g = &grade[&(r["machine"].to_string(), r["part"].to_string())];
        let (name, more) = metal(g, &raw);
        let heavy = if g.starts_with("EN AW") { 2.7e-6 } else { 7.85e-6 };
        let gone = raw.iter().product::<f64>() - done.iter().product::<f64>();
        take("material", &name, &r["machine"], gone * heavy * more);
    }

    for r in d.rows("Parts/stage_metal.csv").iter() {
        take("stages", &r["line"], &r["place"], r.f("kg") * SAWN);
    }

    // screws, earth wires, thin 24 V cables, anodising, hoods with their switches and own circuit boards
    let styles = [("countersunk", "ISO 10642"), ("pan head", "ISO 7380-1")];
    for (m, f) in d.of_machines(r"^screws\.csv$") {
        // a screw whose part gave way to a bought drive is not real
        for r in d.rows(&f).iter().filter(|r| r.get("replaced") != Some("yes")) {
            let norm = styles.iter().find(|s| s.0 == &r["style"]).map_or("ISO 4762", |s| s.1);
            take("material", &format!("{norm} M{}x{}", &r["M"], &r["L"]), &m, 1.0);
        }
    }
    for r in d.rows("Stages/fixings.csv").iter() {
        take("material", &format!("ISO 4762 M{}x{}", &r["M"], &r["length"]), &r["machine"], 1.0);
    }
    // rails on their bars and ball nuts on their blocks, by the same rule as design/src/joinparts.py. HIWIN packs the screws of the MGN5
    let (bar, block) =
        (re(r"(\d+) threads M([\d.]+) every [\d.]+ mm for the rail"), re(r"(\d) threads M([\d.]+) x [\d.]+ on a "));
    for r in d.rows("Stages/stageparts.csv").iter() {
        let place = r["axis"].split('/').next().unwrap_or("");
        if let Some(c) = bar.captures(&r["note"]).filter(|c| &r["role"] == "rail" && &c[2] != "2") {
            let long = if r["note"].contains("every 40 mm") { 10 } else { 8 };
            take("material", &format!("ISO 4762 M3x{long}"), place, num(&c[1]));
        }
        if let Some(c) = block.captures(&r["note"]).filter(|_| &r["role"] == "nut") {
            for long in if &c[2] == "4" { [10, 12] } else { [8, 10] } {
                take("material", &format!("ISO 4762 M{}x{long}", &c[2]), place, num(&c[1]));
            }
        }
    }
    let feeds = d.rows("Electrical/feeds.csv");
    for r in d.rows("Electrical/rails.csv").iter() {
        let place = match &r["rail"] {
            "N02-D" => "N02-D",
            m if m.starts_with("N02") => "N02 rails",
            m => m,
        };
        let frames = r["serves"].split(' ').count() as f64;
        take("control", "earth wire 6 mm2", place, (r.f("supply_m") + 1.5 * frames) * SPARE);
        take("control", "ring lug M6 6 mm2", place, 4.0 * frames);
        take("control", "bus cable 2 x 2 x 0.25 mm2", place, r.f("supply_m") * 0.35 * SPARE);
        // both 24 V feeds of a rail go in one cable where they are thin
        let to = format!("rail {}", &r["rail"]);
        let thin =
            feeds.iter().filter(|f| f["goes_to"] == to && f.f("cable_mm2") <= 0.75 && f.f("volts") == 24.0).count();
        if thin == 2 {
            take("control", "power cable 4 x 0.75 mm2", place, r.f("supply_m") * SPARE);
        }
    }
    for r in d.rows("Parts/anodise.csv").iter() {
        take("contract", "Clear anodising", &r["machine"], r.f("m2") * ANODISE);
    }
    for r in d.rows("Electrical/process_watch.csv").iter().filter(|r| &r["by"] == "duct") {
        take("control", "pressure switch 20-200 Pa", &r["machine"], 1.0);
        take("central", "Extraction", &r["machine"], HOOD);
    }
    for (m, _board) in BOARDS {
        take("contract", "Circuit boards", m, 1.0);
    }

    // the two hand stations stand on one line, as money
    let money = |s: &str| {
        let t = d.rows(&format!("Stations/{s}/purchased.csv"));
        t.iter().map(|r| r.f("quantity") * r.f("each_AUD")).sum::<f64>()
    };
    let (bench, winding) = (money("Bench"), money("Winding"));
    take("contract", "Bench and Winding stations, bought parts", "Winding", winding / (bench + winding));
    out
}

/// How much of each line of the price list waits.
fn gone(d: &Design, wait: &BTreeSet<String>) -> Vec<f64> {
    let waits = |who: &str| who.split(' ').all(|w| wait.contains(w));
    let lines = d.rows(LINES);
    let each = uses(d);
    (lines.iter().zip(&each))
        .map(|(l, u)| {
            let n: f64 = u.iter().filter(|(who, _)| waits(who)).map(|(_, n)| n).sum();
            n.min(l.f("quantity"))
        })
        .collect()
}

/// Price of a list with freight, spares and reserve, as data/cost_parts_only.csv counts it.
fn total(lines: &[Row], less: impl Fn(usize) -> f64) -> f64 {
    let groups =
        ["Bought parts of the machines", "Motors, control and wiring", "Material and fasteners", "Contract-made parts"];
    (lines.iter().enumerate())
        .filter(|(_, l)| groups.contains(&&l["part"]) || l["name"].starts_with("Early delivery"))
        .map(|(i, l)| (l.f("mid_USD") - less(i) * l.f("each_USD")) * if ready(l) { READY } else { RESERVE })
        .sum()
}

/// What a kind of own board saves in the first line without the places that wait.
fn board_saves(d: &Design, kind: &str, wait: &BTreeSet<String>, drives_gone: f64) -> f64 {
    let t = d.rows(&format!("../electronics/{kind}/savings.csv"));
    let of = |n: &str| t.iter().find(|r| &r["name"] == n).map_or(f64::NAN, |r| r.f("value"));
    let saves = of("saving.first_factory_USD");
    let lines = d.rows(LINES);
    let price = |n: &str| lines.iter().find(|l| &l["name"] == n).map_or(f64::NAN, |l| l.f("each_USD"));
    let docks = |m: &str, n: f64| if m == "N02" && wait.contains("N02-D") { n * GROUP / DOCKS } else { 0.0 };
    let sensors = d.rows(SENSORS);
    let buys = |kind: &str, r: &Row| {
        (sensors.iter()).any(|s| {
            s["kind"] == *kind
                && s["place"] == r["machine"]
                && s["item"] == r["item"]
                && ["bought", "none"].contains(&&s["first_line"])
        })
    };
    match kind {
        "R1" => {
            let modules = ["26244", "25821", "26211", "Modbus RTU Relay (D)", "DDR-60G-12", "DDR-15G-5"];
            let rest = ["RS485 terminal block", "feed terminal pair, 24 V lamp", "PSE541-M5"];
            let less = gone(d, wait);
            let old: f64 = (lines.iter().zip(&less))
                .filter(|(l, _)| modules.iter().chain(&rest).any(|m| *m == &l["name"]))
                .map(|(l, n)| n * l.f("each_USD"))
                .sum();
            let boards = d.rows("../electronics/R1/boards.csv");
            let away: Vec<&Row> = boards.iter().filter(|r| wait.contains(&r["rail"])).collect();
            let new: f64 = away.iter().map(|r| of(&format!("board.{}.assembled_USD", &r["variant"]))).sum();
            let wire = of("r1.cable_USD") * away.len() as f64 / boards.len() as f64;
            saves - old + new + wire
        }
        "D4" => {
            let cost = of("d4.first_factory_USD") / of("boards.all");
            saves - drives_gone * (price("CL57E-4A") - cost)
        }
        "T1" | "G1" => {
            let (mut old, mut n) = (0.0, 0.0);
            for r in d.rows(&format!("../electronics/{kind}/use.csv")).iter().filter(|r| &r["use"] == "yes") {
                let q = if wait.contains(&r["machine"]) || buys(kind, r) {
                    r.f("quantity")
                } else {
                    docks(&r["machine"], r.f("quantity"))
                };
                old += q * price(&r["old"]);
                n += q * r["sensors"].split(' ').count() as f64;
            }
            saves - old + n * of(&format!("{}.first_factory_USD", kind.to_lowercase())) / of("boards.factory")
        }
        _ => {
            let (mut old, mut n) = (0.0, 0.0);
            for r in d.rows(&format!("../electronics/{kind}/fit.csv")).iter().filter(|r| &r["fits"] != "no") {
                let q = if wait.contains(&r["machine"]) || buys(kind, r) {
                    r.f("quantity")
                } else {
                    docks(&r["machine"], r.f("quantity"))
                };
                old += q * price(&r["bought"]);
                n += q;
            }
            saves - old + n * of("board.each_USD") * of("boards.all") / of("boards.factory")
        }
    }
}

/// The first line as it is planned: some places wait, and some motors come as a bought kit although the motor cell could make them.
pub fn first(d: &Design) -> Design {
    without(d, &away(d)).with(
        "Motors/inputs/replaces.csv",
        Edit::Rows(Arc::new(|t| {
            t.iter_mut().filter(|r| r.get("first_line") == Some("buy")).for_each(|r| r.set("pieces", 0));
        })),
    )
}

/// The same design with a longer list of places that wait.
pub fn working(d: &Design, place: &str) -> Design {
    let place = place.to_string();
    d.with(
        TABLE,
        Edit::Rows(Arc::new(move |t| {
            t.iter_mut().filter(|r| r["place"] == place).for_each(|r| r.set("state", "works"));
        })),
    )
}

/// The same design without the places of a list: shorter price list, fewer motors, drives and own boards.
pub fn without(d: &Design, wait: &BTreeSet<String>) -> Design {
    let lines = d.rows(LINES);
    let less = gone(d, wait);
    let whole = total(&lines, |i| less[i]);
    let of = |name: &str| (lines.iter().zip(&less)).filter(|(l, _)| &l["name"] == name).map(|(_, n)| n).sum::<f64>();
    // small actuators: the stronger A15L stands at the places that its row names, the L12-50-50 stays bought, all others are an A15
    let list = d.rows("Motors/inputs/replaces.csv");
    let strong = |axis: &str| {
        let mut words = list.iter().filter(|r| &r["made"] == "A15L").flat_map(|r| r["note"].split(' '));
        words.any(|w| w.trim_matches([',', '.', '(', ')']) == axis)
    };
    let strong_gone =
        d.rows("data/motor_space.csv").iter().filter(|r| wait.contains(&r["machine"]) && strong(&r["axis"])).count()
            as f64;
    let pushers: f64 = (lines.iter().zip(&less))
        .filter(|(l, _)| l["name"].starts_with("Actuonix L12") && !l["name"].contains("L12-50-50"))
        .map(|(_, n)| n)
        .sum();
    let drives_gone = of("CL57E-4A");
    let mut motors: BTreeMap<String, f64> = BTreeMap::new();
    for r in list.iter() {
        let name = &r["price_line"];
        let n = match &r["made"] {
            "A15" if &r["kind"] == "L12" => (pushers - strong_gone).max(0.0),
            "A15L" => strong_gone,
            _ if r["kind"].starts_with("station") && wait.contains("Winding") => r.f("pieces"),
            _ if name.is_empty() => 0.0,
            _ => of(name),
        };
        motors.insert(r["bought"].to_string() + &r["made"], n);
    }
    let rows = |f: crate::table::Change| Edit::Rows(f);
    let mut out = d.with(LINES, {
        let less = less.clone();
        rows(Arc::new(move |t| {
            for (r, n) in t.iter_mut().zip(&less).filter(|(_, n)| **n > 0.0) {
                let left = r.f("quantity") - n;
                r.set("mid_USD", r.f("mid_USD") - n * r.f("each_USD"));
                r.set("quantity", left);
            }
        }))
    });
    out = out.with(
        "data/cost_parts_only.csv",
        rows(Arc::new(move |t| t.iter_mut().filter(|r| &r["what"] == "Total").for_each(|r| r.set("mid_USD", whole)))),
    );
    let names = wait.clone();
    out = out.with("Electrical/drives.csv", rows(Arc::new(move |t| t.retain(|r| !names.contains(&r["machine"])))));
    out = out.with(
        "Motors/inputs/replaces.csv",
        rows(Arc::new(move |t| {
            for r in t.iter_mut() {
                let left = r.f("pieces") - motors[&(r["bought"].to_string() + &r["made"])];
                r.set("pieces", left.max(0.0));
            }
        })),
    );
    for kind in ["R1", "D4", "T1", "G1", "I1", "F1"] {
        let saves = board_saves(d, kind, wait, drives_gone);
        let boards = if kind == "D4" { drives_gone } else { 0.0 };
        out = out.with(
            &format!("../electronics/{kind}/savings.csv"),
            rows(Arc::new(move |t| {
                let old = t.iter().find(|r| &r["name"] == "boards.all").map_or(f64::NAN, |r| r.f("value"));
                for r in t.iter_mut() {
                    match &r["name"] {
                        "saving.first_factory_USD" => r.set("value", saves),
                        "d4.first_factory_USD" => r.set("value", r.f("value") * (old - boards) / old),
                        "boards.all" => r.set("value", old - boards),
                        _ => (),
                    }
                }
            })),
        );
    }
    out
}

/// Price of the bought parts and the metal of each place, with freight, spares and reserve. A shared drive counts in equal shares.
pub fn prices(d: &Design) -> BTreeMap<String, f64> {
    let mut out = BTreeMap::new();
    for (l, u) in d.rows(LINES).iter().zip(uses(d)) {
        let each = l.f("each_USD") * if ready(l) { READY } else { RESERVE };
        for (who, n) in u {
            let names: Vec<&str> = who.split(' ').filter(|w| *w != "rails").collect();
            names.iter().for_each(|m| *out.entry(m.to_string()).or_default() += n * each / names.len() as f64);
        }
    }
    out
}

pub fn run(d: &Design) -> Vec<Finding> {
    let table = d.rows(TABLE);
    let wait = away(d);
    let machines = d.rows("../planning/machines.csv");
    let mut bad: Vec<String> = vec![];
    for m in machines.iter() {
        let n = table.iter().filter(|r| r["place"] == m["id"]).count();
        if n != 1 {
            bad.push(format!("{} stands {n} times in the table", &m["id"]));
        }
    }
    let cells = ["mill cell", "motor cell", "gauge cell", "lathe cell"];
    for r in table.iter() {
        let known = ["N02-D", "Winding"].contains(&&r["place"]) || machines.iter().any(|m| m["id"] == r["place"]);
        if !known || !["waits", "option", "works"].contains(&&r["state"]) {
            bad.push(format!("{}: unknown place or state", &r["place"]));
        }
        if &r["state"] == "option" && (r["why"].is_empty() || r["what_gets_worse"].is_empty()) {
            bad.push(format!("the option {} does not say what it adds", &r["place"]));
        }
        if &r["state"] == "waits" {
            let heirs: Vec<&str> = r["job_goes_to"].split(", ").filter(|h| !h.is_empty()).collect();
            if (&r["why"] == "replaced") == heirs.is_empty() {
                bad.push(format!("{} does not say who does its job", &r["place"]));
            }
            for h in heirs.iter().filter(|h| !cells.contains(h)) {
                if !machines.iter().any(|m| &m["id"] == *h) || wait.contains(*h) {
                    bad.push(format!("{h} takes the job of {}, but is not there", &r["place"]));
                }
            }
        }
    }

    // each of our own sensors: made or bought in the first line, and nobody forgotten
    let sensors = d.rows(SENSORS);
    for (kind, file, column, no) in [
        ("T1", "use", "use", "no"),
        ("G1", "use", "use", "no"),
        ("I1", "fit", "fits", "no"),
        ("F1", "fit", "fits", "no"),
    ] {
        let places = d.rows(&format!("../electronics/{kind}/{file}.csv"));
        let here = |r: &&Row| r[column] != *no && !wait.contains(&r["machine"]);
        for r in places.iter().filter(here) {
            let said = (sensors.iter())
                .filter(|s| s["kind"] == *kind && s["place"] == r["machine"] && s["item"] == r["item"])
                .filter(|s| ["ours", "bought", "none"].contains(&&s["first_line"]) && !s["why"].is_empty())
                .count();
            if said != 1 {
                bad.push(format!("{kind} at {} {}: {said} words in first_sensors.csv", &r["machine"], &r["item"]));
            }
        }
        if sensors.iter().filter(|s| s["kind"] == *kind).count() != places.iter().filter(here).count() {
            bad.push(format!("first_sensors.csv has places of {kind} that nothing else knows"));
        }
    }

    // nobody who stays may need one that waits
    let mut need: Vec<String> = vec![];
    for r in d.rows("inputs/line.csv").iter() {
        for w in &wait {
            if ["machine", "needs", "clear"].iter().any(|k| r[*k].split([' ', ',', '|']).any(|x| x == w)) {
                need.push(format!("step {} of the product needs {w}", &r["step"]));
            }
        }
    }
    let plant = d.json("Control/plant.json");
    for lock in crate::table::array(&plant["interlocks"]) {
        let text = lock.to_string();
        let here = |m: &str| re(&format!(r#"["/ ]{}["/ ]"#, regex::escape(m))).is_match(&text);
        let some: Vec<&String> = wait.iter().filter(|w| here(w)).collect();
        if !some.is_empty() && machines.iter().any(|m| !wait.contains(&m["id"]) && here(&m["id"])) {
            need.push(format!("an interlock joins {} with a machine that stays", some[0]));
        }
    }
    for r in d.rows("study/Continuity/graph.csv").iter().filter(|r| !wait.contains(&r["station"])) {
        for n in r["needs"].split(' ').filter(|n| wait.contains(*n)) {
            need.push(format!("{} needs {n}", &r["station"]));
        }
    }

    // more than the list holds would take money out that is not in
    let lines = d.rows(LINES);
    let each = uses(d);
    let mut over: Vec<String> = vec![];
    for (l, u) in lines.iter().zip(&each) {
        let (n, all) = (u.values().sum::<f64>(), l.f("quantity"));
        if n > all * 1.02 + 1.0 {
            over.push(format!("{}: {n:.1} in the machines, {all:.1} in the list", &l["name"]));
        }
    }
    let list = d.rows("data/cost_parts_only.csv");
    let told = list.iter().find(|r| &r["what"] == "Total").map_or(f64::NAN, |r| r.f("mid_USD"));
    if (total(&lines, |_| 0.0) - told).abs() > 5.0 {
        over.push(format!("the list adds up to {:.0}, not to {told:.0}", total(&lines, |_| 0.0)));
    }

    // who takes over has to be large enough
    let stroke = |f: &str, m: &str, x: &str| {
        (d.rows(f).iter())
            .filter(|r| r["axis"].starts_with(m) && &r["dir"] == x && !["jaw"].contains(&r.get("group").unwrap_or("")))
            .map(|r| r.f("stroke"))
            .fold(0.0, f64::max)
    };
    let gauge = d.rows("Gauge/inputs/process.csv");
    let g = |n: &str| gauge.iter().find(|r| &r["name"] == n).map_or(f64::NAN, |r| r.f("value"));
    let plate =
        d.rows(TABLE).iter().find(|r| &r["place"] == "H-Finishing").map_or(vec![], |r| figures(&r["old_limit"]));
    let mut room: Vec<(f64, String)> = (["long_mm", "wide_mm", "thick_mm"].iter().zip(&plate))
        .map(|(n, p)| (g(n) / p, format!("gauge cell, {n}")))
        .collect();
    let mill = d.rows("Mill/data/axes.csv");
    for x in ["x", "y", "z"] {
        let new =
            mill.iter().filter(|r| r["axis"].to_lowercase() == x).map(|r| r.f("high") - r.f("low")).fold(0.0, f64::max);
        room.push((new / stroke("data/axes.csv", "H-Mill-drill/", x), format!("mill cell, {x}")));
    }
    let tight = room.iter().min_by(|a, b| a.0.total_cmp(&b.0)).cloned().unwrap_or((f64::NAN, String::new()));

    // docks: one for each machine that locks a tray in its recorded list
    let locks = |m: &str| {
        let f = format!("study/motion/{m}.json");
        d.exists(&f) && d.text(&f).contains("N02")
    };
    let users = machines.iter().filter(|m| &m["id"] != "N02" && !wait.contains(&m["id"]) && locks(&m["id"])).count();
    let docks = if wait.contains("N02-D") { DOCKS - GROUP } else { DOCKS };

    vec![
        none("first_line.table", "Faults in the table of machines that the first line has", "faults", &bad, 3)
            .basis("planning/first_line.csv against planning/machines.csv, first_sensors.csv against use.csv and fit.csv"),
        none("first_line.needed", "Places that wait although something needs them", "faults", &need, 3)
            .basis("inputs/line.csv, interlocks of Control/plant.json, needs in study/Continuity/graph.csv"),
        none("first_line.adds_up", "Lines of the price list of which the machines use more than there is", "lines", &over, 3)
            .basis("bought parts, motors, cables, modules and metal of every machine from its own tables, against data/cost_lines.csv"),
        least("first_line.reach", "Room in the cell that takes over, over the room of the machine that waits", tight.0, "x", 1.0)
            .worst(tight.1)
            .basis("strokes of data/axes.csv and Mill/data/axes.csv, Gauge/inputs/process.csv"),
        freight(d),
        supplies(d, &wait),
        least("first_line.docks", "Docks over the machines that lock a tray", docks / users as f64, "x", 1.2)
            .worst(format!("{docks:.0} docks, {users} machines"))
            .basis("machines whose recorded list in study/motion names a dock"),
    ]
}

/// Freight and duty, route by route, against the share that the price list books for them.
fn freight(d: &Design) -> Finding {
    let rates = d.rows("inputs/prices.csv");
    let rate =
        |c: &str| rates.iter().find(|r| &r["group"] == "FX" && &r["match"] == c).map_or(f64::NAN, |r| r.f("price"));
    let table = d.rows("../planning/freight.csv");
    let lines = d.rows(LINES);
    let parts: f64 = lines.iter().filter(|l| ready(l)).map(|l| l.f("mid_USD")).sum();
    let mut sum = 0.0;
    let mut guess = 0.0;
    for r in table.iter() {
        let usd = r.f("amount") * r.f("rate") * rate(&r["currency"]);
        // a sum that does not follow from its row makes the whole table worthless
        sum += if (usd - r.f("USD")).abs() <= 1.0 { usd } else { f64::NAN };
        guess += if &r["basis"] == "guess" { usd } else { 0.0 };
    }
    let booked = |n: &str| lines.iter().find(|l| &l["name"] == n).map_or(f64::NAN, |l| l.f("quantity"));
    let same = booked("Freight and duty") == FREIGHT && booked("Spare parts") == SPARES;
    let share = if same { crate::judge::round(100.0 * sum / parts, 1) } else { f64::NAN };
    most("first_line.freight", "Freight and duty of all bought parts, worked out by route", share, "%", FREIGHT)
        .worst(format!("US${sum:.0} on US${parts:.0} of parts, US${guess:.0} of it a guess"))
        .basis("planning/freight.csv against data/cost_lines.csv")
        .note("The weights are our own sums. Nobody has weighed the parts")
}

/// Motor supplies that the first line needs, if every one carries no more than the fullest one of the study does.
fn supplies(d: &Design, wait: &BTreeSet<String>) -> Finding {
    let mut all: BTreeMap<String, (f64, f64)> = BTreeMap::new();
    for r in d.rows("Electrical/drives.csv").iter().filter(|r| r["motor"].starts_with("CS-")) {
        let one = all.entry(r["breaker"].into()).or_default();
        one.0 += r.f("watts");
        one.1 += if wait.contains(&r["machine"]) { 0.0 } else { r.f("watts") };
    }
    let full = all.values().map(|w| w.0).fold(0.0, f64::max);
    // motors stay in their cabinet. The largest group comes first, into the supply where it fits
    let mut left: BTreeMap<String, Vec<f64>> = BTreeMap::new();
    let mut groups: Vec<(&str, f64)> = all.iter().map(|(b, w)| (b.split('-').next().unwrap_or(b), w.1)).collect();
    groups.sort_by(|a, b| b.1.total_cmp(&a.1));
    for (cabinet, watt) in groups.into_iter().filter(|g| g.1 > 0.0) {
        let here = left.entry(cabinet.into()).or_default();
        match here.iter_mut().find(|room| **room >= watt) {
            Some(room) => *room -= watt,
            None => here.push(full - watt),
        }
    }
    let need = left.values().map(Vec::len).sum::<usize>() as f64;
    let name = "NDR-480-48";
    let listed = d.rows(LINES).iter().find(|l| &l["name"] == name).map_or(f64::NAN, |l| l.f("quantity"));
    let out: f64 = d.rows("../planning/swaps.csv").iter().filter(|r| &r["name"] == name).map(|r| r.f("pieces")).sum();
    least(
        "first_line.supplies",
        "Motor supplies of the first line over those that its motors need",
        (listed - out) / need,
        "x",
        1.0,
    )
    .worst(format!("{:.0} supplies, {need:.0} needed, at most {full:.0} W on one", listed - out))
    .basis("Electrical/drives.csv without the machines that wait, planning/swaps.csv")
}

/// For a person: what each place costs.
pub fn show(d: &Design) {
    let state: BTreeMap<String, String> =
        d.rows(TABLE).iter().map(|r| (r["place"].into(), r["state"].into())).collect();
    let mut all: Vec<(String, f64)> = prices(d).into_iter().collect();
    all.sort_by(|a, b| b.1.total_cmp(&a.1));
    for (m, usd) in &all {
        println!("{m:24}{usd:8.0}  {}", state.get(m).map_or("", String::as_str));
    }
    println!("{:24}{:8.0}", "together", all.iter().map(|a| a.1).sum::<f64>());
}
