//! Board finisher N21: does it place well enough, hold its parts, press its probes, clear its own body and fit its cables?

use std::collections::BTreeMap;
use std::f64::consts::PI;

use super::motion::G;
use crate::judge::{Finding, Worst, least, most, none};
use crate::table::{Design, Row, array, found, list, num};

const AT: &str = "Modules/N21/";
const EFFICIENCY: f64 = 0.85; // rolled ball screw
const FRICTION: f64 = 0.02; // guide of the unit with its seals
const AT_SPEED: f64 = 0.5; // share of the holding torque that a 42 mm step motor keeps at 1500 1/min and 48 V, assumed
const VACUUM: f64 = 60_000.0; // Pa below the air outside, small diaphragm pump
const PROBES: f64 = 64.0;
const CHAIN: f64 = 15.0 * 40.0; // mm2 inside
const LEAD: f64 = 0.22; // width of a lead at a pitch of 0.5 mm, JEDEC MO-153

fn rows(d: &Design, name: &str) -> crate::table::Rows {
    d.rows(&format!("{AT}{name}.csv"))
}

/// Error of a placed part: independent causes, so the root of the sum of the squares.
fn placement(d: &Design) -> Finding {
    let all: Vec<(f64, String)> =
        rows(d, "accuracy").iter().map(|r| (r.f("value") * r.f("mm_per_unit"), r["name"].to_string())).collect();
    let sum = all.iter().map(|a| a.0 * a.0).sum::<f64>().sqrt();
    let worst = all.iter().max_by(|a, b| a.0.total_cmp(&b.0)).map_or("", |a| &a.1);
    most("finisher.placement", "Place of a lead beside its pad", sum, "mm", LEAD / 2.0)
        .worst(worst)
        .basis("root of the sum of squares, IPC-A-610 class 2: at most half a lead of 0.22 mm beside the pad")
        .note("The solder pulls small parts straight. That is not counted.")
}

/// Vacuum on the inner area of the tip against twice the weight and the push of the Z axis.
fn hold(d: &Design) -> Finding {
    let up = rows(d, "axes").iter().find(|r| &r["axis"] == "Z").expect("the Z axis").f("accel_mm_s2") / 1000.0;
    let mut worst = Worst::least();
    for r in rows(d, "nozzles").iter() {
        let pull = VACUUM * PI / 4.0 * (r.f("inner_mm") / 1000.0).powi(2);
        worst.see(pull / (r.f("heaviest_g") / 1000.0 * (G + up)), &r["nozzle"]);
    }
    least("finisher.nozzle_hold", "Pull of the vacuum over the force on the heaviest part", worst.value(), "x", 2.0)
        .worst(worst.at)
        .basis("F = p·A at 60 kPa against m·(g + a)")
}

fn torque(d: &Design) -> Finding {
    let mut worst = Worst::least();
    for x in rows(d, "axes").iter() {
        let (lead, kg, a) = (x.f("lead_mm") / 1000.0, x.f("moved_kg"), x.f("accel_mm_s2") / 1000.0);
        let weight = kg * G * if &x["axis"] == "Z" { 1.0 } else { FRICTION };
        // it never pushes and speeds up at the same moment
        let force = weight + (kg * a).max(x.f("push_N"));
        let need = force * lead / (2.0 * PI * EFFICIENCY) + x.f("rotor_kgm2") * a * 2.0 * PI / lead;
        worst.see(x.f("holding_Nm") * AT_SPEED / need, &x["axis"]);
    }
    least("finisher.torque", "Torque of the motors over what the move needs", worst.value(), "x", 1.5)
        .worst(worst.at)
        .basis("T = F·lead/(2π·η) + J·α, half the holding torque at speed")
}

/// The probes press at x = 0. Both guides of Y stand to the east of it, so the beam hangs over.
fn bend(d: &Design) -> Finding {
    let boxes = rows(d, "boxes");
    let find = |n: &str| boxes.iter().find(|r| &r["part"] == n).unwrap_or_else(|| panic!("no {n}"));
    let middle = |n: &str| (find(n).f("x0") + find(n).f("x1")) / 2.0;
    let push = rows(d, "axes").iter().find(|r| &r["axis"] == "Z").expect("the Z axis").f("push_N");
    let (out, span) = (middle("y_unit"), middle("y_rail") - middle("y_unit"));
    let back = find("back");
    let (b, h) = (back.f("y1") - back.f("y0"), back.f("z1") - back.f("z0"));
    let stiff = 69_000.0 * b * h.powi(3) / 12.0; // the plate by itself. The rail of the X unit helps and is not counted
    let sag = push * out * out * (out + span) / (3.0 * stiff);
    most("finisher.probe_sag", "The beam bends under the force of all probes", sag, "mm", 0.3)
        .worst(format!("{push} N at {out:.0} mm from the guide"))
        .basis("beam with an overhang: F·a²·(a + l)/(3·E·I), only the aluminium plate behind the unit")
        .note("The probes have 2.1 mm of travel left beyond their working point.")
}

/// The head and the unit that carries it, lifted to the travel height. Nothing that stands still may reach up to them, at any place.
/// The beam itself rides on its guides and is left to the solids in Modules/N21/src/build.py.
fn travel(d: &Design) -> Finding {
    let (boxes, places) = (rows(d, "boxes"), rows(d, "places"));
    let park = places.iter().find(|r| &r["place"] == "park").expect("the park place").f("z");
    let nozzle = boxes.iter().find(|r| &r["part"] == "nozzle").expect("the nozzle");
    let home = [(nozzle.f("x0") + nozzle.f("x1")) / 2.0, (nozzle.f("y0") + nozzle.f("y1")) / 2.0, nozzle.f("z0")];
    let span = |c: &str| {
        let v: Vec<f64> = places.iter().map(|r| r.f(c)).collect();
        (v.iter().copied().fold(f64::MAX, f64::min), v.iter().copied().fold(f64::MIN, f64::max))
    };
    let (xs, ys) = (span("x"), span("y"));
    let mut worst = Worst::least();
    for m in boxes.iter().filter(|r| ["x", "z"].contains(&&r["group"])) {
        let x = (m.f("x0") + xs.0 - home[0], m.f("x1") + xs.1 - home[0]);
        let y = (m.f("y0") + ys.0 - home[1], m.f("y1") + ys.1 - home[1]);
        let low = m.f("z0") + if &m["group"] == "z" { park - home[2] } else { 0.0 };
        let top = m.f("z1") + if &m["group"] == "z" { park - home[2] } else { 0.0 };
        for s in boxes.iter().filter(|r| &r["group"] == "fixed") {
            let over = x.0 < s.f("x1") && x.1 > s.f("x0") && y.0 < s.f("y1") && y.1 > s.f("y0");
            // parts that stand higher than the whole moving part pass above it, like the tray of the chain
            if over && s.f("z0") < top {
                worst.see(low - s.f("z1"), format!("{} over {}", &m["part"], &s["part"]));
            }
        }
    }
    least("finisher.travel", "Room below the head, at the travel height", worst.value(), "mm", 1.0)
        .worst(worst.at)
        .basis("boxes.csv swept over all of places.csv")
}

fn chains(d: &Design) -> Finding {
    let mut full: BTreeMap<String, f64> = BTreeMap::new();
    for r in rows(d, "chain").iter() {
        *full.entry(r["chain"].into()).or_default() += r.f("pieces") * PI / 4.0 * r.f("diameter_mm").powi(2);
    }
    let mut worst = Worst::most();
    full.iter().for_each(|(c, a)| worst.see(a / CHAIN, c));
    most("finisher.chain_fill", "Share of a cable chain that is filled", worst.value(), "", 0.6)
        .worst(worst.at)
        .basis("sum of the cable areas over 15 x 40 mm, 60 % rule of the chain makers")
}

/// Every wire to a probe goes through both chains, and there is a probe for every pad.
fn probes(d: &Design) -> Finding {
    let mut bad = vec![];
    for c in ["X", "Y"] {
        let n: f64 = rows(d, "chain")
            .iter()
            .filter(|r| &r["chain"] == c && r["what"].starts_with("probe"))
            .map(|r| r.f("pieces"))
            .sum();
        if n != PROBES {
            bad.push(format!("{n} wires in the chain {c}"));
        }
    }
    let bought: f64 =
        rows(d, "purchased").iter().filter(|r| r["name"].starts_with("P75")).map(|r| r.f("quantity")).sum();
    if bought < PROBES {
        bad.push(format!("{bought} probes bought"));
    }
    none("finisher.probes", "Probes without a wire or not bought", "faults", &bad, 3)
        .basis("64 pads of the test field in electronics/rules.csv")
}

/// Thread in the part: 1.4 d in aluminium that is made here, one diameter in bought steel parts, nuts and the frame.
pub(super) fn threads(d: &Design, module: &str, area: &str) -> Finding {
    let mut worst = Worst::least();
    for r in d.rows(&format!("Modules/{module}/joints.csv")).iter() {
        let size = num(&found(r"M([\d.]+)x", &r["screw"]).expect("the size of a screw"));
        let soft = r["into_material"].starts_with("EN AW");
        let need = if soft { 1.4 } else { 1.0 } * size;
        worst.see(r.f("in_thread_mm") / need, format!("{} in {}", &r["screw"], &r["into"]));
    }
    least(&format!("{area}.threads"), "Length of screw in the thread over what it needs", worst.value(), "x", 1.0)
        .worst(worst.at)
        .basis("1.4 d in EN AW-6082, 1.0 d in steel (VDI 2230 class of values)")
}

/// Every screw needs its hole in each part that it passes, and no part may have a hole that no screw uses.
pub(super) fn holes(d: &Design, module: &str, area: &str) -> Finding {
    let rows = |d: &Design, n: &str| d.rows(&format!("Modules/{module}/{n}.csv"));
    let parts = rows(d, "parts");
    let made: BTreeMap<&str, f64> = parts.iter().map(|r| (&r["name"], r.f("quantity"))).collect();
    let mut want: BTreeMap<&str, f64> = made.keys().map(|n| (*n, 0.0)).collect();
    let joints = rows(d, "joints");
    for j in joints.iter() {
        let drilled = (!j["thread_deep_mm"].is_empty()).then(|| &j["into"]);
        for p in j["holds"].split(" + ").chain(drilled) {
            if let Some(n) = want.get_mut(p) {
                *n += j.f("count") / made[p];
            }
        }
    }
    let holes = rows(d, "holes");
    for r in holes.iter().filter(|r| !r["note"].contains("slot")) {
        *want.get_mut(&r["part"]).expect("a part of parts.csv") -= 1.0;
    }
    let wrong: Vec<_> = want.iter().filter(|(_, v)| v.abs() > 0.01).map(|(n, v)| format!("{n} {v:+}")).collect();
    none(&format!("{area}.holes"), "Parts whose holes and screws do not match", "parts", &wrong, 4)
        .basis("holes.csv against joints.csv")
}

/// The switches at the ends of X, Y and Z against the data sheet: Omron SS-01GL with hinge lever.
fn home(d: &Design) -> Finding {
    let (click, spread, free, over, body) = (8.8, 0.8, 13.6, 1.2, 7.3); // OP, its tolerance, FP at most, OT at least, top of the body
    let mut wrong = vec![];
    for r in rows(d, "home").iter() {
        let (flag, slot) = (r.f("flag_over_holes"), r.f("slot"));
        let behind = click - flag; // how far the flag goes on after the click, once the slots are set
        if !(0.3..=over - 0.2).contains(&behind) {
            wrong.push(format!("{}: the lever goes {behind:.2} mm on after the click", &r["axis"]));
        }
        if slot < spread {
            wrong.push(format!("{}: the slots cannot take up the tolerance of the switch", &r["axis"]));
        }
        if click - spread - behind < body {
            wrong.push(format!("{}: the flag hits the body of the switch", &r["axis"]));
        }
        if r.f("ramp_high") < free - (click - spread - behind) {
            wrong.push(format!("{}: the free lever stands higher than the ramp", &r["axis"]));
        }
        if r.f("ramp_high") / r.f("ramp_long") > 0.6 {
            wrong.push(format!("{}: the ramp is too steep for a lever", &r["axis"]));
        }
        if r.f("flat_long") < r.f("edge") + 3.0 {
            wrong.push(format!("{}: the lever falls off the flag behind home", &r["axis"]));
        }
    }
    none("finisher.home_switch", "Home switches that do not click where they should", "faults", &wrong, 3)
        .basis("Omron data sheet SS: OP 8.8 +-0.8, FP 13.6, OT 1.2 mm")
        .note("home.csv, written from the solids by build.py")
}

/// The threads for N21 in the sole plate of N18, worked out again: N21 stands turned by 90 degrees over it.
fn floor(d: &Design) -> Vec<Finding> {
    let joints = rows(d, "joints");
    let j = joints.iter().find(|r| &r["into"] == "N18 sole plate").expect("the screws into N18");
    let near = rows(d, "neighbours");
    let plate = near.iter().find(|r| &r["name"] == "N18 Sole plate").expect("the sole plate");
    let at: Vec<Vec<f64>> = j["places"].split(" | ").map(|p| p.split(' ').map(num).collect()).collect();
    let mut worst = Worst::least();
    for p in &at {
        let edge = [p[0] - plate.f("x0"), plate.f("x1") - p[0], p[1] - plate.f("y0"), plate.f("y1") - p[1]];
        worst.see(edge.into_iter().fold(f64::MAX, f64::min), format!("{} {}", p[0], p[1]));
    }
    let told = rows(d, "n18_holes");
    let mut gap = Worst::least();
    told.iter().for_each(|r| gap.see(r.f("metal_to_next_mm"), &r["next"]));
    // everything that is made here and the bought things that are heavier than a kilogram, on one beam of the deck
    let made: f64 = rows(d, "parts").iter().map(|r| r.f("quantity") * r.f("kg_each")).sum();
    let bought = 7.2 + 1.7 + 6.0 * 0.5 + 2.0; // three units, their motors, six full reels, pump, valve and cables
    let load = (made + bought) * G;
    let mut beam = Worst::least();
    for r in d.rows("Frame/light.csv").iter().filter(|r| &r["name"] == "Deck beam") {
        beam.see(r.f("safety") * r.f("load_N") / (r.f("load_N") + load), &r["no"]);
    }
    vec![
        least(
            "finisher.plate_edge",
            "Metal from a thread for N21 to the edge of N18's plate",
            worst.value(),
            "mm",
            9.0,
        )
        .worst(worst.at)
        .basis("1.5 times the diameter of the screw, joints.csv against the box of the plate"),
        least("finisher.plate_holes", "Metal between a new thread in N18 and the next hole", gap.value(), "mm", 6.0)
            .worst(gap.at)
            .basis("Modules/N21/n18_holes.csv, one diameter of the screw"),
        least("finisher.deck_beam", "Safety of a deck beam with all of N21 on it alone", beam.value(), "x", 2.0)
            .worst(format!("{:.0} kg more", load / G))
            .basis("Frame/light.csv, stress grows with the load"),
    ]
}

/// Every wire on the rail board against the netlist of that board, and the settings word by word against the wires.
fn wiring(d: &Design) -> Finding {
    let net = d.rows("../electronics/R1/made/netlist.csv");
    let list = rows(d, "wires");
    let mine: Vec<&Row> = list.iter().filter(|r| &r["board"] == "R1").collect();
    let mut wrong = vec![];
    let mut used = BTreeMap::new();
    for r in mine.iter().filter(|r| r["socket"].starts_with('J') && !r["pin"].is_empty()) {
        let fits =
            |n: &&Row| n["ref"] == r["socket"] && n["pin"] == r["pin"] && n["variants"].split(' ').any(|v| v == "MV");
        let is = net.iter().find(fits).map_or("not there", |n| &n["net"]);
        if is != &r["net"] {
            wrong.push(format!("{} pin {} is {is}, not {}", &r["socket"], &r["pin"], &r["net"]));
        }
        if let Some(old) = used.insert((r["socket"].to_string(), r["pin"].to_string()), &r["wire"]) {
            wrong.push(format!("{} pin {} has {old} and {}", &r["socket"], &r["pin"], &r["wire"]));
        }
    }
    let words: Vec<u16> =
        (rows(d, "setup")[0]["words"].split(' ')).map(|w| u16::from_str_radix(w, 16).expect("hex")).collect();
    let jobs = ["pin", "film", "light_down", "light_up", "pump", "vacuum", "logic", "motor"];
    for (k, job) in jobs.iter().enumerate() {
        let word = words[3 + k] >> 8; // 1x: one half bridge pulls to 0 V, 2x: a whole bridge gives plus on its A
        let bridge = |n: u16| format!("{}{}", if n < 4 { 'S' } else { 'L' }, n % 4 + 1);
        let out = match word >> 4 {
            1 => format!("{}{}", bridge((word & 15) / 2), if word & 1 == 0 { 'A' } else { 'B' }),
            2 => format!("{}A", bridge(word & 15)),
            _ => "nothing".into(),
        };
        if !mine.iter().any(|r| &r["job"] == *job && r["net"] == out[..]) {
            wrong.push(format!("output {} works {out}, the wire of {job} is elsewhere", k + 1));
        }
        // the board under test must lose its power when the computer goes silent, the part on the nozzle must not fall
        let falls = words[11] >> k & 1 == 1;
        if falls != ["pin", "film", "logic", "motor"].contains(job) {
            wrong.push(format!("{job} does the wrong thing when the computer goes silent"));
        }
    }
    for k in 0..7 {
        let job = format!("volts {}", k + 1);
        if !mine.iter().any(|r| r["job"] == job[..] && r["net"] == format!("AI{}", words[13 + k])[..]) {
            wrong.push(format!("{job} is on another input"));
        }
    }
    if words[20] != 0x40 || !mine.iter().any(|r| &r["net"] == "VAC") {
        wrong.push("the vacuum has no sensor".into());
    }
    none("finisher.wiring", "Faults between wires, rail board and its settings", "faults", &wrong, 4)
        .basis("wires.csv and setup.csv against electronics/R1/made/netlist.csv")
}

/// The wires on the step drive against the netlist of that board. The fourth axis has no encoder and no home switch.
fn drive_wires(d: &Design) -> Finding {
    let net = d.rows("../electronics/D4/made/netlist.csv");
    let list = rows(d, "wires");
    let mut wrong = vec![];
    let mut used = BTreeMap::new();
    for r in list.iter().filter(|r| &r["board"] == "D4") {
        let is =
            net.iter().find(|n| n["part"] == r["socket"] && n["pin"] == r["pin"]).map_or("not there", |n| &n["net"]);
        if is != &r["net"] {
            wrong.push(format!("{} pin {} is {is}, not {}", &r["socket"], &r["pin"], &r["net"]));
        }
        if used.insert((r["socket"].to_string(), r["pin"].to_string()), &r["wire"]).is_some() {
            wrong.push(format!("{} pin {} has two wires", &r["socket"], &r["pin"]));
        }
    }
    // what each axis needs: four ends of the motor, on the channel that the control program calls D3-01.1 to D3-01.4
    let plan = d.json("Modules/N21/plan.json");
    for q in array(&plan["drives"]) {
        let (name, axis) = (q["drive"].as_str().unwrap_or(""), q["axis"].as_str().unwrap_or(""));
        let k = name.rsplit('.').next().unwrap_or("");
        let has = |n: String| list.iter().any(|r| r["net"] == n[..] && r["job"][5..] == axis["N21/".len()..]);
        let mut want = ["AP", "AN", "BP", "BN"].map(|p| format!("PH{k}{p}")).to_vec();
        if q["brake"] == "yes" {
            want.push(format!("BR{k}"));
        }
        if q["motor"] != "CS-20H" {
            want.extend(["AP", "AN", "BP", "BN"].map(|p| format!("Q{k}{p}")));
            want.push(format!("HM{k}"));
        }
        wrong.extend(want.into_iter().filter(|n| !has(n.clone())).map(|n| format!("{axis} lacks {n}")));
    }
    none("finisher.drive_wires", "Faults between wires and step drive", "faults", &wrong, 4)
        .basis("wires.csv against electronics/D4/made/netlist.csv and the drives of plan.json")
}

/// Current of each output and of each fuse of the rail board.
fn currents(d: &Design) -> Finding {
    let mut fuse: BTreeMap<String, f64> = BTreeMap::new();
    let mut worst = Worst::most();
    for r in rows(d, "wires").iter().filter(|r| &r["board"] == "R1") {
        let n = &r["net"];
        if ["S24F", "S24G", "L24A", "L24B", "L24C", "L24D"].contains(&n) {
            *fuse.entry(n.to_string()).or_default() += r.f("amps");
        } else if n.len() == 3 && (n.starts_with('S') || n.starts_with('L')) {
            worst.see(r.f("amps") / 1.3, format!("{} at {n}", &r["job"]));
        }
    }
    for (n, a) in fuse {
        worst.see(a / 0.8, format!("fuse {n}"));
    }
    most(
        "finisher.currents",
        "Current of the outputs and fuses of the rail board over their limit",
        worst.value(),
        "x",
        1.0,
    )
    .worst(worst.at)
    .basis("wires.csv. Limits: 1.3 A for a bridge, 0.8 A for a fuse at 50 °C, electronics/R1/README.md")
    .note("The currents of the magnet and of the film motor are guesses.")
}

/// The inputs of the tester end at 6.6 V. A limit close to that would let any higher voltage pass.
fn limits(d: &Design) -> Finding {
    let mut worst = Worst::most();
    for board in list(&d.path("../electronics")) {
        for f in list(&d.path(&format!("../electronics/{board}"))) {
            if f.starts_with("tests") && f.ends_with(".csv") {
                let t = d.rows(&format!("../electronics/{board}/{f}"));
                for r in t.iter().filter(|r| &r["kind"] == "volts") {
                    worst.see(r.f("high"), format!("{board}/{f}: {}", &r["step"]));
                }
            }
        }
    }
    most("finisher.limits", "Highest limit of a voltage in the tests of the boards", worst.value(), "V", 5.0)
        .worst(worst.at)
        .basis("electronics/*/tests*.csv. The inputs of R1 measure to 6.6 V, everything above reads the same")
}

/// Time of N21 for all boards of one factory, from the moves of its jobs.
fn hours(d: &Design) -> Finding {
    let plan = d.json("Modules/N21/plan.json");
    let jobs = &plan["machines"]["N21"];
    let minutes = |job: &str| -> f64 {
        let moves: f64 = array(&jobs["moves"][job]).iter().map(|m| m["seconds"].as_f64().expect("seconds")).sum();
        let looks: usize = jobs["looks"][job].as_object().map_or(0, |o| o.values().map(|v| array(v).len()).sum());
        let acts = jobs["acts"][job].as_object().map_or(0, |o| o.len());
        (moves + 0.8 * acts as f64 + 1.5 * looks as f64) / 60.0
    };
    let mut count: BTreeMap<String, f64> = BTreeMap::new();
    for r in d.rows("../electronics/R1/boards.csv").iter() {
        let v = &r["variant"];
        *count
            .entry(if v.len() == 2 && v != "MV" || v == "M" { "R1".into() } else { format!("R1_{v}") })
            .or_default() += 1.0;
    }
    if let Some(t) = d.rows_if("../electronics/D4/savings.csv") {
        count.insert("D4".into(), t.iter().find(|r| &r["name"] == "boards.all").map_or(0.0, |r| r.f("value")));
    }
    count.insert("C1".into(), 1.0);
    for board in ["I1", "F1"] {
        let t = d.rows(&format!("../electronics/{board}/savings.csv"));
        count.insert(board.into(), t.iter().find(|r| &r["name"] == "boards.panels").expect("panels").f("value"));
    }
    for board in ["T1", "G1"] {
        let t = d.rows(&format!("../electronics/{board}/programs.csv"));
        count.insert(board.into(), t.iter().map(|r| r.f("panel")).fold(0.0, f64::max));
    }
    let mut total = 0.0;
    let mut parts = vec![];
    for (board, n) in &count {
        // every small board of a panel: two programs of 8 s and its questions of 0.7 s, OpenOCD starts anew for each. Assumed
        let steps = array(&jobs["products"]).iter().filter_map(|p| p.as_str()?.strip_suffix(" test"));
        let plan = steps.filter(|p| p.split('_').next() == Some(board)).max().filter(|_| !board.starts_with('R'));
        let asks = plan.map_or(0.0, |p| {
            let file = p.replacen(&format!("{board}_"), "tests_", 1).replace(board.as_str(), "tests");
            let rows = d.rows(&format!("../electronics/{board}/{file}.csv"));
            let of = |k: &str| rows.iter().filter(|r| &r["kind"] == k && r["what"].contains('@')).count() as f64;
            (of("load") * 8.0 + of("ask") * 0.7) / 60.0
        });
        let mine: Vec<&String> = (jobs["moves"].as_object().expect("jobs").keys())
            .filter(|j| j.strip_prefix(&format!("{board} ")).is_some_and(|k| !k.contains("way back")))
            .chain(plan.filter(|p| p != board).and_then(|p| {
                let name = format!("{p} test");
                (jobs["moves"].as_object().expect("jobs").keys()).find(|j| **j == name)
            }))
            .collect();
        assert!(!mine.is_empty(), "no job for {board}");
        let each: f64 = mine.iter().map(|j| minutes(j)).sum::<f64>() + asks + 1.5; // 0.5 min for the test itself, 1 min to change the board
        let fill = 20.0 * (mine.len() - 1) as f64; // a person changes the reels, assumed
        total += (n * each + fill) / 60.0;
        parts.push(format!("{board}: {n} of {each:.1} min"));
    }
    most("finisher.hours", "Time to place and test all boards of one factory", total, "h", 48.0)
        .worst(parts.join(", "))
        .basis("moves of plan.json, 1.5 s a picture, 0.8 s for everything that switches, 20 min for new reels, 8 s to load a program into a sensor and 0.7 s a question (assumed). Limit: two of the 30 days")
        .note("The time of N21 alone. The oven, the printer and N08 work at the same time on other boards.")
}

/// Adds the price up again from the lists.
pub(super) fn price(d: &Design, module: &str, area: &str, limit: f64) -> Finding {
    let rows = |d: &Design, n: &str| d.rows(&format!("Modules/{module}/{n}.csv"));
    let t = rows(d, "price");
    let line = |r: &Row| if &r["USD"] == "NO DATA" { None } else { Some(r.f("USD")) };
    let sum: Option<f64> = t.iter().filter(|r| &r["group"] != "total").map(line).sum();
    let listed = t.iter().filter(|r| &r["group"] == "bought").count();
    let names = rows(d, "purchased").len();
    let f = most(
        &format!("{area}.price"),
        "Price of the parts of the module without freight and reserve",
        sum,
        "USD",
        limit,
    )
    .basis(format!("Modules/{module}/price.csv, added up again"));
    if listed == names { f } else { f.worst(format!("{names} things to buy, {listed} with a price")) }
}

/// Kinds of boards that leave the line placed, loaded with their program and tested, without a person. Once without this module and once with it.
fn projects(d: &Design) -> Finding {
    let rules = d.rows("../electronics/rules.csv");
    let rule = |n: &str| rules.iter().find(|r| &r["name"] == n).unwrap_or_else(|| panic!("no rule {n}")).f("value");
    let fits = |r: &Row, m: &str| {
        let most = |side: &str| rule(&format!("{m}.{side}"));
        r.f("x_mm") <= most("x") && r.f("y_mm") <= most("y") && r.f("high_mm") <= most("high")
    };
    let list = d.rows("../planning/projects.csv");
    let free: Vec<&Row> = list.iter().filter(|r| r["left_for_hands"].is_empty()).collect();
    let before = free.iter().filter(|r| fits(r, "N08") && &r["program"] == "no" && r.f("test_A") == 0.0).count();
    let amps = 2.0 * rule("field.amp"); // 48 V comes in through two pads of the test field
    let fine =
        |r: &Row| r.f("gram") <= rule("N21.gram") && r.f("pitch_mm") >= rule("N21.pitch") && r.f("test_A") <= amps;
    let after = free.iter().filter(|r| (fits(r, "N08") || fits(r, "N21")) && fine(r)).count();
    let more = after as f64 / before.max(1) as f64;
    least("finisher.projects", "Kinds of boards the line finishes alone, over the same without N21", more, "x", 2.0)
        .worst(format!("{before} without it, {after} with it, of {} kinds", list.len()))
        .basis("the hardest part, program and test current in planning/projects.csv against electronics/rules.csv")
        .note("The list is a choice of useful boards. It counts the board and not the housing around it.")
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = vec![placement(d), hold(d), torque(d), bend(d), travel(d), chains(d), probes(d), home(d)];
    out.extend([threads(d, "N21", "finisher"), holes(d, "N21", "finisher"), price(d, "N21", "finisher", 2000.0)]);
    out.extend(floor(d));
    out.extend([
        wiring(d),
        drive_wires(d),
        currents(d),
        limits(d),
        hours(d),
        projects(d),
        crate::models::panel_stand::finding(d),
    ]);
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::faults;
    use crate::judge::Status;

    /// Runs where the finished program may not start: shows the results and proves the planted faults of this area.
    #[test]
    fn every_fault_of_the_finisher_is_noticed() {
        let d = Design::here();
        for f in run(&d) {
            println!("{}", f.line());
            assert_ne!(f.status, Status::Fail, "{}", f.id);
        }
        let mine: Vec<_> = faults::list().into_iter().filter(|f| f.notices.starts_with("finisher.")).collect();
        assert!(mine.len() >= 8);
        for f in mine {
            let after = run(&d.with(f.table, f.change.clone()));
            let hit = after.iter().find(|r| r.id == f.notices).expect("a result with that name");
            assert_eq!(hit.status, Status::Fail, "not noticed: {}", f.name);
        }
    }
}
