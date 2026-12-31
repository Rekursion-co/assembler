//! Electrical: is every wire protected, thick enough and on the buying list, and does the power add up?

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::f64::consts::PI;

use serde_json::Value;

use crate::judge::{Finding, Worst, g, missing, most, none};
use crate::table::{Design, Row, Rows, array, axis, floats, found, num, numbers, re, text};

type Pair = (String, String);
type Box3 = ([f64; 3], [f64; 3]);

// IEC 60204-1 table 6, method B2 from 0.75 mm². Below that: cautious values for bundled signal wires.
const AMPACITY: [(f64, f64); 10] = [
    (0.14, 1.0),
    (0.25, 2.5),
    (0.34, 3.5),
    (0.5, 5.0),
    (0.75, 8.5),
    (1.0, 10.1),
    (1.5, 13.1),
    (2.5, 17.4),
    (4.0, 23.0),
    (6.0, 30.0),
];
const TOGETHER: f64 = 0.7; // share of the motors at full load at one moment, assumption of the design
const SUPPLY_W: f64 = 480.0;
const BAUD: f64 = 115200.0;

fn carries(mm2: f64) -> f64 {
    AMPACITY.iter().find(|a| a.0 == mm2).unwrap_or_else(|| panic!("no rating for {mm2} mm²")).1
}

/// Every wire of every machine. N02 has four lists.
fn wires(d: &Design) -> Vec<(String, Row)> {
    let lists = d.of_machines(r"^wires.*\.csv$");
    lists.into_iter().flat_map(|(m, f)| d.rows(&f).iter().map(|w| (m.clone(), w.clone())).collect::<Vec<_>>()).collect()
}

fn ampacity(d: &Design) -> Finding {
    let mut worst = Worst::most();
    for (m, w) in wires(d).iter().filter(|w| w.1.f("area_mm2") != 0.0) {
        worst.see(w.f("amps") / carries(w.f("area_mm2")), format!("{m} {}", &w["device"]));
    }
    most("electrical.wire_load", "Current over what the wire may carry, worst wire", worst.value(), "", 1.0)
        .worst(worst.at)
        .basis("IEC 60204-1 table 6, B2, 40 °C")
}

fn drop(d: &Design) -> Finding {
    let mut worst = Worst::most();
    wires(d).iter().for_each(|(m, w)| worst.see(w.f("drop_pct"), format!("{m} {}", &w["device"])));
    most("electrical.voltage_drop", "Largest voltage drop in a machine wire", worst.value(), "%", 3.0)
        .worst(worst.at)
        .basis("read from wires.csv")
        .note("Long motor cables carry no figure yet.")
}

/// Each breaker group of motors hangs on 480 W supplies.
fn groups(d: &Design) -> Vec<Finding> {
    let mut worst = Worst::most();
    let mut n = 0.0;
    for r in d.rows("Papers/Electrician/circuits.csv").iter().filter(|r| re(r"^D\d-F\d").is_match(&r["circuit"])) {
        n += 1.0;
        worst.see(r.f("running_W"), &r["circuit"]);
    }
    let supplies: f64 = (d.rows("Electrical/terminals_to_buy.csv").iter())
        .filter(|r| r["item"].starts_with("48 V motor supply"))
        .map(|r| r.f("quantity"))
        .sum();
    let load = worst.value().map(|w| w * TOGETHER / (SUPPLY_W * supplies / n));
    let amps = worst.value().map(|w| w / 48.0 / 16.0);
    vec![
        most(
            "electrical.group_supply",
            "Load of the fullest motor group over its share of the 48 V supplies",
            load,
            "",
            0.8,
        )
        .worst(&*worst.at)
        .basis("P·0.7 over 480 W per supply, 20 % reserve")
        .note(format!("{supplies} supplies for {n} groups")),
        most(
            "electrical.group_breaker",
            "Full current of the fullest motor group over its 16 A breaker",
            amps,
            "",
            1.0,
        )
        .worst(worst.at)
        .basis("I = P/U"),
    ]
}

/// Every cable needs a fuse or breaker where it starts, no bigger than the cable can bear. IEC 60204-1, 7.2.
fn protection(d: &Design) -> Vec<Finding> {
    let (buy, feeds) = (d.rows("Electrical/terminals_to_buy.csv"), d.rows("Electrical/feeds.csv"));
    let count = |pattern: &str| -> f64 {
        let p = re(&format!("(?i){pattern}"));
        buy.iter().filter(|r| p.is_match(&r["item"])).map(|r| r.f("quantity")).sum()
    };
    let named = (d.rows("Electrical/circuits.csv").iter())
        .filter(|c| !c["supply"].contains("230 V") && re(r"^[BC]\d+$").is_match(&c["breaker"]))
        .count() as f64;
    let bare = count(r"^(24|48) V (motor )?supply") - named.min(count(r"^supply breaker"));
    let mut bad = BTreeSet::new();
    let mut order = vec![];
    let mut wrong = |f: String| {
        if bad.insert(f.clone()) {
            order.push(f);
        }
    };
    for r in d.rows("Electrical/rails.csv").iter() {
        for kind in ["logic", "switched"] {
            let (need, name) = (r.f(&format!("{kind}_A")), format!("{} {kind}", &r["rail"]));
            let fits = |f: &Row| need <= f.f("protection_A") && f.f("protection_A") <= carries(f.f("cable_mm2"));
            if !feeds.iter().find(|f| f["feed"] == *name).is_some_and(fits) {
                wrong(name);
            }
        }
    }
    for f in feeds.iter() {
        if f.f("protection_A") == 0.0 || f.f("load_A") > f.f("protection_A") {
            wrong(f["feed"].into());
        }
    }
    let ways: f64 = (buy.iter().filter(|r| r["item"].starts_with("Fuse block")))
        .map(|r| r.f("quantity") * num(&found(r"for (\d+) blade", &r["item"]).expect("ways of a fuse block")))
        .sum();
    let short = (feeds.len() as f64 - ways - count(r"^(fuse terminal|heater breaker)")).max(0.0);
    let first = order.iter().take(3).cloned().collect::<Vec<_>>().join(", ");
    vec![
        most(
            "electrical.supply_breakers",
            "Power supplies without a breaker in the 230 V feed",
            bare.max(0.0),
            "supplies",
            0.0,
        )
        .worst("power cabinet")
        .basis("IEC 60204-1 7.2.7"),
        most(
            "electrical.rail_fuses",
            "24 and 48 V cables without a fitting fuse where they start",
            order.len() as f64 + short,
            "feeds",
            0.0,
        )
        .worst(if first.is_empty() { "power cabinet".into() } else { first })
        .basis("IEC 60204-1 7.2.4: load < fuse < what the cable carries"),
    ]
}

/// From the supply to the device: feed cable and wire of the machine together, warm copper.
fn total_drop(d: &Design) -> Finding {
    let mut wire: HashMap<String, f64> = HashMap::new();
    for (m, w) in wires(d) {
        let v = wire.entry(m).or_default();
        *v = v.max(w.f("drop_pct"));
    }
    let mut worst = Worst::most();
    for f in d.rows("Electrical/feeds.csv").iter() {
        let feed = 200.0 * 0.0225 * f.f("length_m") * f.f("load_A") / f.f("cable_mm2") / f.f("volts");
        let rail = f["feed"].rsplit_once(' ').map_or(&f["feed"], |x| x.0);
        let machine = if rail.starts_with("N02") { "N02" } else { rail };
        worst.see(feed + wire.get(machine).unwrap_or(&0.0), &f["feed"]);
    }
    most("electrical.total_drop", "Voltage lost between supply and device, worst feed", worst.value(), "%", 5.0)
        .worst(worst.at)
        .basis("ΔU = 2·ρ·L·I/A, ρ = 0.0225 at 70 °C. IEC 60204-1 12.5")
}

/// Everything behind the main contactors, per phase, and what leaks to earth through each residual current device.
fn contactors(d: &Design) -> Vec<Finding> {
    let (mut phase, mut leak): (BTreeMap<String, f64>, BTreeMap<String, f64>) = Default::default();
    for r in d.rows("Electrical/circuits.csv").iter() {
        if r["contactors"].contains("both") {
            *phase.entry(r["phase"].into()).or_default() += r.f("input_A");
        }
        *leak.entry(r["residual_device"].into()).or_default() += r.f("leakage_mA");
    }
    let (mut p, mut q) = (Worst::most(), Worst::most());
    phase.into_iter().for_each(|(k, v)| p.see(v, k));
    leak.into_iter().for_each(|(k, v)| q.see(v / 30.0, k));
    vec![
        most(
            "electrical.contactor_load",
            "Current of the fullest phase through the main contactors",
            p.value(),
            "A",
            25.0,
        )
        .worst(p.at)
        .basis("LC1D25: 25 A. All supplies at full power")
        .note("They switch 230 V only. No direct current passes through them."),
        most(
            "electrical.leakage_sum",
            "Normal leakage through one residual current device over its rating",
            q.value(),
            "",
            0.4,
        )
        .worst(q.at)
        .basis("2 mA for each supply (data sheet), 3.5 mA for each servo drive (assumption)")
        .note("Measure the servo drives. Above half the rating the device trips for nothing."),
    ]
}

fn leakage(d: &Design) -> Finding {
    let papers: BTreeSet<String> = (d.rows("Papers/Electrician/circuits.csv").iter())
        .map(|r| r["earth_leakage"].to_string())
        .filter(|v| !v.is_empty())
        .collect();
    let parts: BTreeSet<String> = (d.rows("Electrical/terminals_to_buy.csv").iter())
        .filter(|r| r["item"].contains("esidual"))
        .filter_map(|r| found(r"(\d+ mA)", &r["item"]))
        .collect();
    let names = |s: &BTreeSet<String>| s.iter().cloned().collect::<Vec<_>>().join(", ");
    let differ = papers.symmetric_difference(&parts).count() as f64;
    most("electrical.leakage_agrees", "Different earth leakage ratings in papers and parts", differ, "values", 0.0)
        .worst(format!("papers {}, parts {}", names(&papers), names(&parts)))
        .basis("the same rating must appear in both")
}

fn bought(d: &Design) -> Finding {
    let bill = d.bill();
    let need = [
        ("earth wire and earth bar", ["earth", "protective conductor"]),
        ("cable glands", ["gland", "gland"]),
        ("cable chains or spiral wrap", ["cable chain", "spiral wrap"]),
        ("ferrules", ["ferrule", "ferrule"]),
        ("main breaker", ["main breaker", "main breaker"]),
        ("230 V feed cable", ["feed cable", "mains cable"]),
    ];
    let gone: Vec<String> = (need.iter())
        .filter(|(_, words)| !bill.iter().any(|b| words.iter().any(|w| b.contains(w))))
        .map(|n| n.0.into())
        .collect();
    none("electrical.material", "Kinds of wiring material that nobody has put on the buying list", "kinds", &gone, 99)
        .basis("search of data/cost_lines.csv")
}

fn sensors(d: &Design) -> Finding {
    let bare: Vec<String> = (wires(d).iter())
        .filter(|(_, w)| w["part"].is_empty() && w["device"].contains("watch"))
        .map(|(m, w)| format!("{m} {}", &w["device"]))
        .collect();
    none("electrical.unnamed_sensors", "Wired monitoring sensors without a chosen product", "sensors", &bare, 3)
        .basis("wires.csv, column part")
}

/// The study counts the walls of a box one by one.
fn plain(name: &str) -> String {
    re(r" wall ?\d").replace_all(name, "").into_owned()
}

/// Groups with something on them that has a wire: motors of stages, units and slides, placed motors, sensors and valves.
fn cabled(d: &Design) -> BTreeSet<Pair> {
    let mut out: BTreeSet<Pair> = (d.rows("data/motor_space.csv").iter())
        .filter(|r| !r["group"].is_empty())
        .map(|r| (r["machine"].into(), r["group"].into()))
        .collect();
    let of = |e: &Value, g: &Value| (text(&e["machine"]).to_string(), text(g).to_string());
    for e in array(&d.json("data/stages.json")) {
        out.extend(array(&e["_solids"]).iter().filter(|s| text(&s["role"]) == "motor").map(|s| of(e, &s["group"])));
    }
    for f in ["plan", "own"] {
        let there =
            |v: &Value| !matches!(v, Value::Null | Value::Bool(false)) && v != &Value::from("") && v != &Value::from(0);
        out.extend(
            array(&d.json(&format!("Slides/{f}.json"))).iter().filter(|e| there(&e["act"])).map(|e| of(e, &e["group"])),
        );
    }
    for e in array(&d.json("Units/units.json")) {
        out.extend(array(&e["boxes"]).iter().filter(|b| text(&b["name"]) == "motor").map(|b| of(e, &b["group"])));
    }
    for (m, q) in d.json("data/source.json").as_object().unwrap() {
        // a hand gauge has no wires
        let Some(list) = d.rows_if(&format!("Machines/{m}/wires.csv")) else { continue };
        let mut place: HashMap<String, &str> = HashMap::new();
        for p in array(&q["parts"]) {
            place.entry(plain(text(&p["name"]))).or_insert(text(&p["group"]));
        }
        for w in list.iter().filter(|w| &w["cable"] != "motor cable") {
            out.extend(w["device"].split(" + ").filter_map(|n| place.get(n)).map(|g| (m.clone(), g.to_string())));
        }
    }
    out
}

/// Every moving group with something wired on it needs a free place for its cable loop, and the place must be long enough for the move.
fn cable_room(d: &Design) -> Finding {
    let source = d.json("data/source.json");
    let list = d.rows("data/cable_loops.csv");
    let have: BTreeMap<Pair, &Row> = list.iter().map(|r| ((r["machine"].into(), r["group"].into()), r)).collect();
    let moving = |(m, g): &Pair| {
        let q = &source[m];
        !q["spin"][g].is_null() || array(&q["poses"]).iter().any(|p| floats(&p[g]).iter().any(|v| v.abs() > 0.05))
    };
    let moves: Vec<Pair> = cabled(d).into_iter().filter(moving).collect();
    let mut bad: BTreeSet<String> =
        moves.iter().filter(|k| !have.contains_key(*k)).map(|(m, g)| format!("{m} {g}")).collect();
    let small: HashSet<String> = (d.rows("data/motor_space.csv").iter())
        .filter(|r| r["motor"].starts_with("Actuonix"))
        .map(|r| r["item"].into())
        .collect();
    for ((m, g), r) in &have {
        let mut size = numbers(&r["room_mm"], &['x']);
        size.sort_by(f64::total_cmp);
        let (way, bend) = (r.f("travel"), r.f("bend_mm"));
        let tight = r["shape"].starts_with("U loop") && (size[size.len() - 1] < way + bend || size[1] < 2.0 * bend);
        // flat cable carries 1.2 A at most: small actuators and signals, no motor
        let motor = |n: &str| n.strip_suffix(" motor").is_some_and(|n| !small.contains(n));
        let thin = r["shape"].contains("flat cable") && r["what"].split(", ").any(motor);
        if &r["result"] != "free" || tight || thin {
            bad.insert(format!("{m} {g}"));
        }
    }
    let bad: Vec<String> = bad.into_iter().collect();
    none("electrical.cable_room", "Moving groups without a free place for the loop of their cables", "groups", &bad, 4)
        .basis("data/cable_loops.csv, searched in the recorded poses by design/src/cables.py")
        .note(format!("{} groups, {} of them carry a motor, a sensor or a valve themselves", have.len(), moves.len()))
}

/// Everything that a monitoring duty can point to.
struct Signals {
    uses: HashMap<String, Vec<Pair>>, // machine -> (terminal, use)
    products: HashMap<Pair, [String; 2]>,
    looks: HashSet<[String; 3]>,
    meters: HashSet<Pair>,
    axes: HashMap<String, Vec<Pair>>,
    logic: HashSet<String>,
}

impl Signals {
    fn read(d: &Design) -> Signals {
        let mut uses: HashMap<String, Vec<Pair>> = HashMap::new();
        for (m, f) in d.of_machines(r"^terminals.*\.csv$") {
            for t in d.rows(&f).iter() {
                let c = t.f("channel");
                let way = match &t["terminal"] {
                    "DIO8" => {
                        if c <= 8.0 {
                            " in"
                        } else {
                            " out"
                        }
                    }
                    "RL8" => {
                        if c > 8.0 {
                            " in"
                        } else {
                            " out"
                        }
                    }
                    _ => "",
                };
                uses.entry(m.clone()).or_default().push((format!("{}{way}", &t["terminal"]), t["use"].into()));
            }
        }
        let chosen: HashMap<Pair, String> = (d.rows("Parts/choice.csv").iter())
            .map(|r| ((r["machine"].into(), r["item"].into()), r["part_number"].into()))
            .collect();
        let mut products = HashMap::new();
        for (m, w) in wires(d) {
            let k = (m, w["device"].to_string());
            let real = chosen.get(&k).cloned().unwrap_or_default();
            products.insert(k, [w["part"].into(), real]);
        }
        let look = |f: &str| -> HashSet<[String; 3]> {
            d.rows(f).iter().map(|r| ["machine", "camera", "check"].map(|k| r[k].into())).collect()
        };
        let mut axes = HashMap::new();
        for r in d.rows("data/axes.csv").iter().filter(|r| !r["motor"].is_empty()) {
            let items = re(r", | \+ ").split(&r["items"]).map(|n| (r["machine"].into(), n.into())).collect();
            axes.insert(r["axis"].into(), items);
        }
        Signals {
            uses,
            products,
            looks: look("Control/looks.csv").intersection(&look("Control/vision.csv")).cloned().collect(),
            meters: (d.rows("Control/looks.csv").iter())
                .filter(|r| &r["by"] == "meter")
                .map(|r| (r["machine"].into(), r["check"].into()))
                .collect(),
            axes,
            logic: d.rows("Electrical/Safety/logic.csv").iter().map(|r| r["name"].into()).collect(),
        }
    }

    fn wired(&self, name: &str, modules: &[&str], machine: &str) -> bool {
        let same = |u: &str| u == name || re(r"^N02-\d+ ").replace(u, "") == name;
        self.uses.get(machine).is_some_and(|l| l.iter().any(|(t, u)| modules.contains(&t.as_str()) && same(u)))
    }

    /// Why the signal of one monitoring duty cannot be read. r: a row of inputs/watches.csv.
    fn missing(&self, d: &Design, r: &Row) -> Vec<String> {
        let (m, kind) = (&r["machine"], &r["kind"]);
        let names: Vec<&str> = r["signal"].split(" + ").map(str::trim).collect();
        let lost = |good: &dyn Fn(&str) -> bool| -> Vec<String> {
            names.iter().filter(|n| !good(n)).map(|n| n.to_string()).collect()
        };
        match kind {
            "input" => lost(&|n| self.wired(n, &["DIO8 in", "RL8 in"], m)),
            "level" | "level mean" | "vacuum" => {
                let full = if &r["unit"] == "uA" { 20000.0 } else { 5000.0 }; // AI8: 0 to 5 V in mV, or 4 to 20 mA in uA
                let q: Vec<f64> = r["limit"].replace("outside ", "").split(" to ").map(num).collect();
                let good = q.iter().all(|v| 0.0 < *v && *v <= full) && q.is_sorted();
                let mut out = if good { vec![] } else { vec![format!("limit {}", &r["limit"])] };
                out.extend(lost(&|n| self.wired(n, &["AI8"], m)));
                out
            }
            "look" => lost(&|n| {
                let (camera, check) = n.split_once(": ").unwrap_or((n, ""));
                self.looks.contains(&[m.into(), camera.into(), check.into()])
            }),
            "meter" => lost(&|n| self.meters.contains(&(m.into(), n.into()))),
            "position" => lost(&|n| {
                // one side of a pair is called Z3a or Z3b, its axis Z3
                let (a, item) = n.split_once(' ').unwrap_or((n, ""));
                let a = format!("{m}/{}", a.trim_end_matches(['a', 'b']));
                self.axes.get(&a).is_some_and(|l| l.contains(&(m.into(), item.into())))
            }),
            "heat" => lost(&|n| {
                let (at, what) = n.split_once(": ").unwrap_or((m, n));
                self.wired(what, &["TC1"], at)
            }),
            "safety" => lost(&|n| self.logic.contains(n)),
            "sensor" => {
                let product = r["product"].to_string();
                let on = |n: &str| self.products.get(&(m.into(), n.into())).is_some_and(|p| p.contains(&product));
                let mut out = lost(&on);
                if !priced(d, &product) {
                    out.push(format!("{product} has no price"));
                }
                out
            }
            _ => vec![format!("unknown kind {kind}")],
        }
    }
}

fn priced(d: &Design, name: &str) -> bool {
    d.rows("inputs/prices.csv").iter().any(|r| {
        ["order", "control"].contains(&&r["group"])
            && r.f("price") > 0.0
            && re(&format!("^(?:{})$", &r["match"])).is_match(name)
    })
}

/// The hole in the cover of a fume box is the measuring orifice: pressure behind it at the planned air, and what share of that air the switch still accepts.
fn air_switch(d: &Design, r: &Row) -> Vec<String> {
    let limit = r.f("limit");
    if r["holes"].is_empty() || !(20.0..=200.0).contains(&limit) {
        return vec!["no tap, or the limit is outside 20 to 200 Pa".into()];
    }
    let fumes = d.rows("inputs/fumes.csv");
    let air = fumes.iter().find(|p| p["place"] == r["machine"]).map_or(0.0, |p| p.f("air_m3_h"));
    if air == 0.0 {
        return vec![]; // hood for chips: its pressure is measured on the day the gate is set
    }
    let Some(hole) = found(r"outlet (\d+) mm", &r["holes"]).map(|h| num(&h)) else {
        return vec!["no hole that fits the planned air".into()];
    };
    let speed = air / 3600.0 / (0.62 * PI / 4.0 * (hole / 1000.0).powi(2));
    let left = (limit / (1.2 / 2.0 * speed * speed)).sqrt();
    if (0.5..=0.85).contains(&left) {
        vec![]
    } else {
        vec![format!("the switch opens at {:.0}% of the planned air", 100.0 * left)]
    }
}

fn way(v: &str) -> (usize, f64) {
    (axis(&v[1..2]), if v.starts_with('+') { 1.0 } else { -1.0 })
}

fn six(v: &[f64]) -> Box3 {
    ([v[0], v[1], v[2]], [v[3], v[4], v[5]])
}

/// The eye as boxes in machine coordinates: body 14.5 x 13 x 3.5 mm, cable end 4.5 mm and 10 mm for the bend, arm and foot of the holder. Sheet EX-10, page 13.
fn seat(r: &Row) -> (usize, f64, Vec<Box3>) {
    let ((k, s), (u, side)) = (way(&r["axis"]), way(&r["cable"]));
    let p = r.xyz();
    let (mut lo, mut hi) = (p.map(|v| v - 6.5), p.map(|v| v + 6.5));
    (lo[u], hi[u]) = (p[u] - 7.25, p[u] + 7.25);
    (lo[k], hi[k]) = (p[k].min(p[k] - s * 3.5), p[k].max(p[k] - s * 3.5));
    let (mut a, mut b) = (lo, hi);
    (a[u], b[u]) = if side > 0.0 { (hi[u], hi[u] + 14.5) } else { (lo[u] - 14.5, lo[u]) };
    let mut out = vec![(lo, hi), (a, b), six(&numbers(r["foot"].split(" > ").next().unwrap(), &[' ']))];
    out.extend(r["arm"].split(';').map(|x| six(&numbers(x, &[' ']))));
    (k, s, out)
}

fn three(v: &Value) -> [f64; 3] {
    let v = floats(v);
    if v.len() < 3 { [0.0; 3] } else { [v[0], v[1], v[2]] }
}

/// Every box of the machine at the places it takes against group g: recorded poses and ten places on each move between two of them.
fn around(d: &Design, m: &str, q: &Value, g: &str, mut see: impl FnMut(&str, [f64; 3], [f64; 3])) {
    let group: HashMap<String, &str> =
        array(&q["parts"]).iter().map(|p| (plain(text(&p["name"])), text(&p["group"]))).collect();
    let mut boxes: Vec<(String, String, [f64; 3], [f64; 3])> = (array(&q["parts"]).iter())
        .filter(|p| text(&p["name"]) != "Part eye")
        .map(|p| (text(&p["name"]).into(), text(&p["group"]).into(), three(&p["centre"]), three(&p["size"])))
        .collect();
    for (t, c) in [("data/motor_space.csv", "motor of "), ("Parts/choice.csv", "real ")] {
        for r in d.rows(t).iter() {
            if &r["machine"] != m || r["centre"].is_empty() || r["box"].is_empty() || &r["item"] == "Part eye" {
                continue;
            }
            let own = if r.has("group") && !r["group"].is_empty() {
                r["group"].to_string()
            } else {
                group.get(r["item"].split(" + ").next().unwrap()).unwrap_or(&"").to_string()
            };
            let at = |n: &str| {
                let v = numbers(&r[n], &[' ', 'x']);
                [v[0], v[1], v[2]]
            };
            boxes.push((format!("{c}{}", &r["item"]), own, at("centre"), at("box")));
        }
    }
    let shapes = d.json("Stages/shapes.json");
    for r in d.rows("Stages/adapters.csv").iter().filter(|r| &r["machine"] == m) {
        for a in array(&shapes[&r["no"]]["add"]) {
            let (lo, hi) = six(&floats(a));
            let mid = std::array::from_fn(|i| (lo[i] + hi[i]) / 2.0);
            let size = std::array::from_fn(|i| hi[i] - lo[i]);
            boxes.push((r["no"].into(), r["group"].into(), mid, size));
        }
    }
    let poses = array(&q["poses"]);
    let mut steps = vec![(0, 0, 0.0)];
    for v in array(&q["moves"]) {
        let (i, j) = (v[0].as_u64().unwrap() as usize, v[1].as_u64().unwrap() as usize);
        steps.extend((0..11).map(|n| (i, j, n as f64 / 10.0)));
    }
    let places = |n: &str| -> Vec<[f64; 3]> {
        let at: Vec<[f64; 3]> = poses.iter().map(|p| three(&p[n])).collect();
        let at = |i: usize| at.get(i).copied().unwrap_or([0.0; 3]);
        steps.iter().map(|&(i, j, w)| std::array::from_fn(|k| at(i)[k] + (at(j)[k] - at(i)[k]) * w)).collect()
    };
    let mine = places(g);
    for (name, own, c, size) in boxes {
        let mut lo: [f64; 3] = std::array::from_fn(|i| c[i] - size[i] / 2.0);
        let mut hi: [f64; 3] = std::array::from_fn(|i| c[i] + size[i] / 2.0);
        let spin = &q["spin"][&own];
        if !spin.is_null() && own != g {
            let (ax, o) = (spin[0].as_u64().unwrap() as usize, three(&spin[1]));
            let [i, j] = [[1, 2], [0, 2], [0, 1]][ax];
            let turn = q["angle"][&own].as_f64().unwrap_or(360.0).min(360.0).to_radians();
            let (mut a, mut b) = ([f64::INFINITY; 2], [f64::NEG_INFINITY; 2]);
            for x in [lo[i] - o[i], hi[i] - o[i]] {
                for y in [lo[j] - o[j], hi[j] - o[j]] {
                    for n in -36..=36 {
                        let (s, c) = (turn * n as f64 / 36.0).sin_cos();
                        for (k, v) in [x * c - y * s, x * s + y * c].into_iter().enumerate() {
                            (a[k], b[k]) = (a[k].min(v), b[k].max(v));
                        }
                    }
                }
            }
            (lo[i], hi[i], lo[j], hi[j]) = (o[i] + a[0], o[i] + b[0], o[j] + a[1], o[j] + b[1]);
        }
        let mut seen = HashSet::new();
        for (a, b) in places(&own).iter().zip(&mine) {
            let v: [f64; 3] = std::array::from_fn(|i| ((a[i] - b[i]) * 100.0).round() / 100.0);
            if seen.insert(v.map(|x| (x * 100.0).round() as i64)) {
                see(&name, std::array::from_fn(|i| lo[i] + v[i]), std::array::from_fn(|i| hi[i] + v[i]));
            }
        }
    }
}

/// One sensor on a machine: does it stand where the tables of the buyer and of the workshop have it, is it free on every move, and does it see its target?
fn eye(d: &Design, r: &Row) -> Vec<String> {
    let m = &r["machine"];
    let source = d.json("data/source.json");
    let q = &source[m];
    let Some(part) = array(&q["parts"]).iter().find(|p| text(&p["name"]) == &r["signal"]) else {
        return vec!["is not in the machine".into()];
    };
    let mut bad = vec![];
    let (k, s, boxes) = seat(r);
    let same = |x: &&Row| &x["machine"] == m && x["item"] == r["signal"];
    let choice = d.rows("Parts/choice.csv");
    let centre = choice.iter().find(same).map_or("", |c| &c["centre"]);
    let c = numbers(centre, &[' ']);
    let mid = |i: usize| (boxes[0].0[i] + boxes[0].1[i]) / 2.0;
    if c.len() < 3 || (0..3).any(|i| (mid(i) - c[i]).abs() > 1.0) {
        bad.push(format!("Parts/choice.csv has it at {}", if centre.is_empty() { "no place" } else { centre }));
    }
    let holders = d.rows("Holders/holders.csv");
    match holders.iter().find(same).filter(|h| h.has("solid") && &h["solid"] == "clean") {
        None => bad.push("no clean holder".into()),
        Some(h) => {
            let shapes = d.json("Holders/shapes.json");
            let m2 = |v: &&Value| text(&v[0]) == "thread" && v[6].as_f64() == Some(2.0);
            if array(&shapes[&h["no"]]["holes"]).iter().filter(m2).count() != 2 {
                bad.push("no two threads M2 in the holder".into());
            }
        }
    }
    let holes = d.rows(&format!("Machines/{m}/holes.csv"));
    if holes.iter().filter(|x| x["joint"].contains(&format!("{m}-W1-"))).count() < 2 {
        bad.push("no two holes in the machine".into());
    }
    let (face, gap) = (r.xyz()[k], r.f("gap_mm"));
    let mut beam: Vec<(f64, f64)> = (0..3).map(|i| (mid(i) - 2.0, mid(i) + 2.0)).collect(); // 4 mm wide
    let (a, b) = (face + s * 0.5, face + s * (gap - 1.0));
    beam[k] = (a.min(b), a.max(b));
    let target = re(&format!("^(?:{})$", &r["target"]));
    let (mut hit, mut sees) = (BTreeSet::new(), false);
    around(d, m, q, text(&part["group"]), |name, a, b| {
        if boxes.iter().any(|(lo, hi)| (0..3).all(|i| lo[i] + 0.3 < b[i] && a[i] + 0.3 < hi[i])) {
            hit.insert(name.to_string());
        }
        if target.is_match(&plain(name)) {
            let near = if s > 0.0 { a[k] } else { b[k] } - face;
            let over = (0..3).filter(|i| *i != k).all(|i| a[i] < beam[i].1 && beam[i].0 < b[i]);
            sees |= (near * s - gap).abs() < 0.6 && over;
        }
    });
    bad.extend(hit.iter().map(|v| format!("hits {v}")));
    if !sees {
        bad.push(format!("does not see {} from {gap} mm", &r["target"]));
    }
    bad
}

/// Is the part held, is the air drawn off, is the energy off: every such duty needs a signal that exists, or a sensor with a product, a price, a place and holes.
fn watches(d: &Design) -> Finding {
    let list = d.rows("inputs/watches.csv");
    let signals = Signals::read(d);
    let want: BTreeSet<Pair> = (d.rows("study/R51/power/hazards.csv").iter())
        .filter(|r| !["coast", "pinch"].contains(&&r["chain"]))
        .map(|r| (r["module"].into(), r["chain"].into()))
        .collect();
    let mut got: BTreeMap<Pair, usize> = BTreeMap::new();
    list.iter().for_each(|r| *got.entry((r["machine"].into(), r["duty"].into())).or_default() += 1);
    let mut bad: Vec<String> =
        want.iter().filter(|k| !got.contains_key(*k)).map(|(m, x)| format!("{m} {x}: not decided")).collect();
    let odd = got.iter().filter(|(k, n)| **n > 1 || !want.contains(*k));
    bad.extend(odd.map(|((m, x), _)| format!("{m} {x}: decided twice, or no duty")));
    for r in list.iter() {
        let sensor = &r["kind"] == "sensor";
        let mut lost = signals.missing(d, r);
        if !sensor {
            lost.iter_mut().for_each(|v| v.push_str(": not there"));
        }
        if r["proves"].is_empty() || r["limit"].is_empty() || sensor != (&r["decision"] != "existing signal") {
            lost.push("row not complete".into());
        }
        match &r["decision"] {
            "duct" => lost.extend(air_switch(d, r)),
            "on the machine" => lost.extend(eye(d, r)),
            _ => {}
        }
        bad.extend(lost.iter().map(|v| format!("{} {}: {v}", &r["machine"], &r["duty"])));
    }
    let old = wires(d).iter().filter(|w| w.1["device"].ends_with(" watch")).count();
    if old != list.iter().filter(|r| &r["decision"] == "duct").count() {
        bad.push(format!("{old} wires of monitoring switches, wires.csv is older than inputs/watches.csv"));
    }
    let q = "Monitoring duties without a signal, a product, a place or holes";
    let f = none("electrical.watches_placed", q, "faults", &bad, 3)
        .basis("inputs/watches.csv against wiring, camera checks, price list, holes and every recorded move")
        .note("Limits marked as assumed have to be read at the first machine.");
    if bad.is_empty() { f.worst(format!("{} duties decided", list.len())) } else { f }
}

/// Time to ask every module on the fullest RS485 line once. Modbus RTU, 11 bits per character.
fn bus(d: &Design) -> Finding {
    let mut lines: BTreeMap<String, usize> = BTreeMap::new();
    d.rows("Control/address.csv").iter().for_each(|r| *lines.entry(r["line"].into()).or_default() += 1);
    let most_ = lines.values().max().copied();
    let line = lines.iter().find(|x| Some(*x.1) == most_).map_or("", |x| x.0);
    let each = (8.0 + 5.0 + 16.0) * 11.0 / BAUD + 2.0 * 0.00175 + 0.005; // question, answer, two pauses, 5 ms for the module to answer
    let time = most_.map(|n| n as f64 * each * 1000.0);
    most("electrical.bus_scan", "Time to read all modules of the fullest sensor line once", time, "ms", 500.0)
        .worst(format!("line {line}, {} modules", most_.unwrap_or(0)))
        .basis("Modbus RTU at 115,200 baud")
        .note("Fast stops must not rely on this line. The 5 ms answer time is an assumption.")
}

/// Main switch against the sum of all supplies.
fn main_current(d: &Design) -> Finding {
    let watts: f64 = (d.rows("Electrical/terminals_to_buy.csv").iter())
        .filter(|r| re(r"V (motor )?supply").is_match(&r["item"]))
        .map(|r| found(r"(\d+) W", &r["item"]).map_or(0.0, |w| num(&w)) * r.f("quantity"))
        .sum::<f64>()
        / 0.92;
    most(
        "electrical.main_current",
        "Current of all supplies at full power, per phase",
        watts / (3.0 * 230.0),
        "A",
        32.0,
    )
    .worst(format!("{:.1} kW", watts / 1000.0))
    .basis("I = P/(3·230 V), balanced phases, filter of 36 A behind a breaker of 32 A")
}

/// Do the lists of the three cabinets hold everything that the other tables need, without two devices in one place?
fn cabinets(d: &Design) -> Finding {
    let id = "electrical.cabinet_layout";
    let lists =
        ["layout", "connections", "terminals", "heat"].map(|n| d.rows_if(&format!("Electrical/Cabinets/{n}.csv")));
    let [Some(lay), Some(joins), Some(ends), Some(warm)]: [Option<Rows>; 4] = lists else {
        return missing(id, "Faults in the lists of the cabinets", "IEC 60204-1 17.2", "No cabinet lists.");
    };
    let mut bad = vec![];
    let mut place: BTreeMap<Pair, usize> = BTreeMap::new();
    lay.iter().for_each(|r| *place.entry((r["cabinet"].into(), r["device"].into())).or_default() += 1);
    bad.extend(place.iter().filter(|p| *p.1 > 1).map(|((c, v), _)| format!("{v} stands twice in {c}")));
    let size = |r: &Row| ["x", "y", "width", "height"].map(|k| r.f(k));
    for (i, a) in lay.iter().enumerate() {
        let [x, y, w, h] = size(a);
        for b in lay[i + 1..].iter().filter(|b| b["cabinet"] == a["cabinet"] && b["on"] == a["on"]) {
            let [u, v, p, q] = size(b);
            if x < u + p - 0.1 && u < x + w - 0.1 && y < v + q && v < y + h {
                bad.push(format!("{} on {}", &a["device"], &b["device"]));
            }
        }
        if x < 0.0 || y < 0.0 || &a["on"] == "plate" && (x + w > 750.0 || y + h > 1150.0) {
            bad.push(format!("{} outside", &a["device"]));
        }
    }
    let (drives, circuits) = (d.rows("Electrical/drives.csv"), d.rows("Electrical/circuits.csv"));
    let mut need: BTreeSet<Pair> = BTreeSet::new();
    for r in drives.iter() {
        need.insert((r["drive"][..2].into(), r["drive"].split('.').next().unwrap().into()));
    }
    for c in circuits.iter() {
        if c["supply"].contains(" V ") && !c["supply"].contains("230 V") {
            need.insert((c["cabinet"].into(), format!("G:{}", &c["circuit"])));
        }
        need.insert(("power".into(), format!("FB:{}", &c["circuit"])));
        need.insert(("power".into(), c["residual_device"].into()));
    }
    need.extend(["K1", "K2", "A1", "Q0", "Z1", "G9"].map(|v| ("power".into(), v.into())));
    bad.extend(need.iter().filter(|k| !place.contains_key(*k)).map(|(c, v)| format!("{v} has no place in {c}")));
    let whole = ["from_device", "from_terminal", "to_device", "to_terminal", "colour", "mm2"];
    let open = joins.iter().filter(|w| whole.iter().any(|k| w[*k].trim().is_empty()));
    bad.extend(open.map(|w| format!("wire {} has an open end", &w["wire"])));
    let mut used: BTreeMap<(String, String, String), usize> = BTreeMap::new();
    for w in joins.iter() {
        for (a, b) in [("from_device", "from_terminal"), ("to_device", "to_terminal")] {
            *used.entry((w["cabinet"].into(), w[a].into(), w[b].into())).or_default() += 1;
        }
    }
    let on: HashSet<(&str, &str)> = used.keys().map(|k| (k.1.as_str(), k.2.as_str())).collect();
    for r in drives.iter() {
        let (u, a) = r["drive"].split_once('.').unwrap_or((&r["drive"], ""));
        if !on.contains(&(u, format!("motor plug {a}").as_str())) && !on.contains(&(u, "U V W PE")) {
            bad.push(format!("{} has no motor wire", &r["drive"]));
        }
        if !a.is_empty() && !on.iter().any(|(x, t)| *x == u && t.ends_with(&format!(" {a}DI1"))) {
            bad.push(format!("{} has no home switch", &r["drive"]));
        }
    }
    let feeds = d.rows("Electrical/feeds.csv");
    let blade = feeds.iter().filter(|f| &f["protection"] == "blade fuse");
    let bare = blade.filter(|f| !ends.iter().any(|e| e["feed"] == f["feed"]));
    bad.extend(bare.map(|f| format!("{} has no fuse place", &f["feed"])));
    let mut fuse: BTreeMap<Pair, usize> = BTreeMap::new();
    ends.iter().for_each(|e| *fuse.entry((e["block"].into(), e["number"].into())).or_default() += 1);
    bad.extend(fuse.iter().filter(|x| *x.1 > 1).map(|((b, n), _)| format!("{b}.{n} used twice")));
    // a clamping point of a rail terminal or a screw of a bar takes one wire
    let single = re(r"^(PE\d|X0B|X0V|X12Z?|X230N|X400|XH|XZ|X24[CFLRS]|D\d-F\d[+-])$");
    let full = used.iter().filter(|(k, n)| **n > 1 && single.is_match(&k.1));
    bad.extend(full.map(|(k, n)| format!("{} {}:{} holds {n} wires", k.0, k.1, k.2)));
    let earth = d.rows("Electrical/Cabinets/earth.csv");
    let mut bars: BTreeMap<&str, usize> = BTreeMap::new();
    for e in earth.iter() {
        *bars.entry(&e["part"]).or_default() += 1;
        *bars.entry(&e["to"]).or_default() += 1;
    }
    let full = bars.iter().filter(|(k, n)| k.starts_with("frame bar") && **n > 24);
    bad.extend(full.map(|(k, n)| format!("{k} holds {n} wires on 24 screws")));
    let rails = d.rows("Electrical/rails.csv");
    let machines: BTreeSet<&str> = rails.iter().flat_map(|q| q["serves"].split_whitespace()).collect();
    let bare = machines.iter().filter(|m| !earth.iter().any(|e| e["part"] == *format!("machine {m}")));
    bad.extend(bare.map(|m| format!("{m} is not earthed")));
    let hot = warm.iter().filter(|h| h.f("inside_C_with_fans") > h.f("limit_C"));
    bad.extend(hot.map(|h| format!("{} gets {} C", &h["cabinet"], &h["inside_C_with_fans"])));
    none(id, "Faults in the lists of the cabinets: places, wires with two ends, fuse numbers, heat", "faults", &bad, 3)
        .basis("IEC 60204-1 11.2 and 17.2, heat over fans and walls as in cabinets.py")
        .note(format!(
            "{} devices, {} wires. Sizes marked as assumption in cabinets.py have to be measured on the real parts.",
            lay.len(),
            joins.len()
        ))
}

/// Brakes and other loads that a stop has to switch off: do they hang on the plus that the contactors take away, and does its fuse carry them?
fn stop_feed(d: &Design) -> Finding {
    let feeds = d.rows("Electrical/feeds.csv");
    let (mut bad, mut seen) = (vec![], 0);
    for (machine, f) in d.of_machines(r"^cores.*\.csv$") {
        let name = f.rsplit('/').next().unwrap();
        let rail = format!("{machine}{}", name["cores".len()..name.len() - 4].replace('_', "-"));
        let wires = d.rows(&f.replace("cores", "wires"));
        let mut amps = 0.0f64;
        for c in d.rows(&f).iter() {
            let Some(v) = c["use"].strip_prefix("common contact for ") else { continue };
            let w = wires.iter().find(|w| &w["device"] == v).expect("a wire for each contact");
            let switched = &c["device_terminal"] == "24S+";
            if switched {
                amps = amps.max(w.f("amps"));
            }
            if re("(?i)brake|magnet|solenoid|hoist").is_match(&format!("{v}{}", &w["signal"])) {
                seen += 1;
                if !switched {
                    bad.push(format!("{rail} {v} on {}", &c["device_terminal"]));
                }
            }
        }
        let q = feeds.iter().find(|q| q["feed"] == *format!("{rail} switched")).expect("switched feed of a rail");
        let (load, fuse) = (q.f("load_A"), q.f("protection_A"));
        if amps > load + 1e-6 || load > fuse {
            bad.push(format!("{rail}: {} A on a feed planned for {load} A with {fuse} A", g(amps)));
        }
    }
    let q = "Brakes, magnets and solenoids that a stop does not switch off, or whose fuse is too small";
    let n = (seen > 0).then_some(bad.len() as f64);
    most("electrical.stop_feed", q, n, "loads", 0.0)
        .worst(bad.iter().take(3).cloned().collect::<Vec<_>>().join("; "))
        .basis("cores.csv against feeds.csv")
        .note(format!("{seen} loads looked at"))
}

/// A lever switch may work 60 times a minute under load (Omron SS). Does every axis that turns faster have a sensor without contact, wired as one, and one to buy?
fn home_switches(d: &Design) -> Finding {
    let mut kind: HashMap<String, HashSet<String>> = HashMap::new();
    if let Some(t) = d.rows_if("Electrical/Cabinets/connections.csv") {
        for w in t.iter() {
            for (a, b) in [("from_device", "from_terminal"), ("to_device", "to_terminal")] {
                if let Some(x) = w[a].strip_prefix("home switch ") {
                    kind.entry(x.into()).or_default().insert(w[b].into());
                }
            }
        }
    }
    let axes = d.rows("data/axes.csv");
    let (mut fast, mut bad) = (BTreeSet::new(), vec![]);
    for h in d.rows("Electrical/home_switches.csv").iter() {
        let Some(a) = axes.iter().find(|a| a["axis"] == h["axis"]) else { continue };
        if &a["dir"] != "r" || !a["motor"].starts_with("CS-") || a["motor_rpm"].is_empty() {
            continue;
        }
        let v = a.f("motor_rpm") / found(r"(\d+):1", &a["gearing"]).map_or(1.0, |r| num(&r));
        if v <= 60.0 {
            continue;
        }
        fast.insert(h["axis"].to_string()); // a pair has two switches on one axis
        if !h["mount"].contains("inductive") {
            bad.push(format!("{} has a lever switch at {v:.0} turns a minute", &h["axis"]));
        }
        let three = kind.get(&h["axis"]).is_some_and(|k| k.contains("+") && k.contains("-"));
        if !kind.is_empty() && !three {
            bad.push(format!("{} is not wired with three wires", &h["axis"]));
        }
    }
    let have: f64 = (d.rows("Electrical/terminals_to_buy.csv").iter())
        .filter(|r| r["item"].starts_with("Home sensor without contact"))
        .map(|r| r.f("quantity"))
        .sum();
    if have < fast.len() as f64 {
        bad.push("too few sensors on the buying list".into());
    }
    let q = "Fast turning axes with a home switch that wears out or does not fit the drive";
    none("electrical.home_switch_speed", q, "axes", &bad, 3)
        .basis("Omron SS data sheet, 60 operations a minute; CL57E manual 2.2.3")
        .note(format!("{} axes turn faster than 60 a minute", fast.len()))
}

/// The program reads two thermocouples at each heater, the limit relay a third. Copper wire between a thermocouple and its
/// terminal makes a second junction in the warm machine, and the reading is wrong by the warmth of that place.
fn thermocouples(d: &Design) -> Finding {
    let plant = d.json("Control/plant.json");
    let (mut need, mut bad) = (0, vec![]);
    for (m, q) in plant["machines"].as_object().expect("machines of the plan") {
        for (name, h) in q["heaters"].as_object().into_iter().flatten() {
            need += array(&h["sensors"]).len() + 1;
            let wires = d.rows(&format!("Machines/{m}/wires.csv"));
            match wires.iter().find(|w| w["device"] == **name) {
                Some(w) if w.f("cores") > 2.0 => bad.push(format!("{m} {name}: thermocouples in a copper cable")),
                Some(_) => {}
                None => bad.push(format!("{m} {name}: no wire")),
            }
        }
    }
    let list = d.rows("Electrical/terminals_to_buy.csv");
    let have: f64 = list.iter().filter(|r| r["item"].starts_with("Thermocouple")).map(|r| r.f("quantity")).sum();
    bad.extend((have as usize..need).map(|_| "one not on the buying list".to_string()));
    none("electrical.thermocouples", "Thermocouples that are not bought or run through copper wire", "faults", &bad, 3)
        .basis(format!("{need} sensors: heaters of Control/plant.json, one more for each limit relay"))
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = vec![ampacity(d), drop(d)];
    out.extend(groups(d));
    out.extend(protection(d));
    out.push(total_drop(d));
    out.extend(contactors(d));
    out.extend([leakage(d), bought(d), sensors(d), watches(d), cable_room(d), bus(d), main_current(d)]);
    out.push(missing(
        "electrical.short_circuit",
        "Short-circuit current of the building at the main switch",
        "AS/NZS 3000, needs the feed of the building",
        "No building chosen. A licensed electrician must supply the figure.",
    ));
    out.extend([cabinets(d), stop_feed(d), home_switches(d), thermocouples(d)]);
    out.push(missing(
        "electrical.emc",
        "Disturbance of sensors and cameras by 200 step motors",
        "IEC 61000-6-2/-4",
        "Needs a measurement with motors running (trial T1).",
    ));
    out
}
