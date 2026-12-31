//! Rail board R1: does one board carry, read, switch and answer everything that the bought modules of a rail do today?
//!
//! Resistors, coils and the net of every pin come from electronics/R1/made/netlist.csv and parts.csv, the loads from the wiring
//! lists of the machines. Figures of the chips stand here, each with its data sheet. Nobody has built or measured the board.

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};

use crate::judge::{Finding, Worst, least, missing, most, none};
use crate::models::gerber;
use crate::table::{Design, Row, Rows, found, num, numbers, re};

const R1: &str = "../electronics/R1";

// Feeds. IEC 61131-2 lets 24 V range from 19.2 to 28.8 V. The converters of the cabinets hold it far closer.
const FEED: (f64, f64, f64) = (19.2, 24.0, 28.8);
const V33: (f64, f64, f64) = (3.25, 3.3, 3.35); // TLV755P: 1 %, and a little for the load
const MCU_MOST_V: f64 = 3.6; // STM32G070, highest operating voltage. 4.0 V destroys it
const MCU_LEAST_MA: f64 = 6.9; // STM32G070 at 64 MHz, typical at 25 °C
const MCU_MOST_MA: f64 = 8.4; // the same at 85 °C
const AROUND_C: f64 = 40.0; // IEC 60204-1: electrical equipment has to work at 40 °C
const BOX_K: f64 = 5.5; // W/m²K, closed box of sheet steel in still air
const HOT: f64 = 1.5; // resistance of a transistor at 125 °C over that at 25 °C, usual curve

// DRV8870: both transistors at their most, supply current awake, junction to air on the maker's board, highest supply voltage
const DRV: Bridge = Bridge { high: 0.360, low: 0.320, awake_a: 0.010, k_w: 41.1, most_c: 125.0, most_v: 45.0 };
const DRV_SENSE_X: f64 = 10.0; // current limit = VREF / (10 · R)
const PFET: (f64, f64, f64) = (0.048, 75.0, 125.0); // UT4421G at 10 V: Ohm, K/W on 1 square inch, °C of our choice
const BUCK_LOW_OHM: f64 = 0.180; // LMR14030, most
const BUCK_KW: f64 = 42.5;
const BUCK_KHZ: f64 = 400.0; // least, with the resistor for 500 kHz
const LDO_KW: f64 = 231.1; // TLV755P, SOT-23-5
const NPN: (f64, f64) = (417.0, 150.0); // PBSS4140T on the smallest lands: K/W, °C
const COIL: (f64, f64) = (4.9, 0.8); // FXL0630 10 µH: saturates at 4.9 A, inductance 20 % below its name
const PTC_HOLD: [(f64, f64); 6] = [(23.0, 1.10), (40.0, 0.93), (50.0, 0.83), (60.0, 0.73), (70.0, 0.63), (85.0, 0.50)];
const PTC_OHM: f64 = 0.200; // SMD1812B110TF/33, most after soldering
/// SMD1812P260TF/16 in the two groups of 12 V, which feed our own actuators
const PTC2_HOLD: [(f64, f64); 6] = [(23.0, 2.60), (40.0, 2.30), (50.0, 2.15), (60.0, 2.00), (70.0, 1.85), (85.0, 1.63)];
const PIN_A: f64 = 5.0; // 3025WVS and crimp terminal 43030, one pin
const LED_V: (f64, f64) = (1.5, 2.4); // red lamp: at a few µA (assumed) and most at 20 mA
const PIN_NA: (f64, f64) = (70.0, 150.0); // STM32G070 data sheet, most leakage of a pin of the type FT_a (AI1 to AI5) and TT_a (AI6, AI7)
const ACTUATOR_OHM: f64 = 250.0; // the usual input for 4 to 20 mA. The data sheet of the actuators does not say it
const CLAMP_V: f64 = 42.1; // SMBJ26A at its full pulse

struct Bridge {
    high: f64,
    low: f64,
    awake_a: f64,
    k_w: f64,
    most_c: f64,
    most_v: f64,
}

fn table(d: &Design, name: &str) -> Rows {
    d.rows(&format!("{R1}/{name}.csv"))
}

/// Which wiring list belongs to a rail. N02 has four rails.
fn list(rail: &str, what: &str) -> String {
    match rail.strip_prefix("N02-") {
        Some(x) => format!("Machines/N02/{what}_{x}.csv"),
        None => format!("Machines/{rail}/{what}.csv"),
    }
}

fn rails(d: &Design) -> Vec<String> {
    d.rows("Electrical/rails.csv").iter().map(|r| r["rail"].to_string()).collect()
}

/// The circuit: resistors between two nets, with the value that the buying list gives them.
struct Circuit {
    pins: Rows,
    parts: Rows,
}

impl Circuit {
    fn new(d: &Design) -> Circuit {
        Circuit { pins: table(d, "made/netlist"), parts: table(d, "parts") }
    }

    /// Ohm, Farad or Henry, and the tolerance as a share.
    fn value(&self, kind: &str) -> Option<(f64, f64)> {
        let r = self.parts.iter().find(|r| &r["group"] == "board" && &r["kind"] == kind)?;
        let text = format!("{} {}", &r["value"], &r["what"]);
        let c = re(r"([\d.]+) (kOhm|Ohm|nF|uF|uH)\b").captures(&text)?;
        let k = match &c[2] {
            "Ohm" => 1.0,
            "kOhm" => 1e3,
            "nF" => 1e-9,
            _ => 1e-6,
        };
        Some((num(&c[1]) * k, found(r"([\d.]+) %", &text).map_or(0.0, |t| num(&t) / 100.0)))
    }

    /// Change with the temperature of the resistor between two nets, per K.
    fn per_k(&self, a: &str, b: &str) -> Option<f64> {
        let kinds = self.kind_of(a, b, 'R');
        let one = |k: &String| {
            let r = self.parts.iter().find(|r| &r["group"] == "board" && &r["kind"] == k)?;
            found(r"([\d.]+) ppm", &r["value"]).map(|t| num(&t) * 1e-6)
        };
        kinds
            .iter()
            .map(one)
            .collect::<Option<Vec<_>>>()
            .filter(|v| !v.is_empty())
            .map(|v| v.into_iter().fold(0.0, f64::max))
    }

    fn kind_of(&self, a: &str, b: &str, letter: char) -> Vec<String> {
        let on = |net: &str| -> HashMap<String, String> {
            let mine = self.pins.iter().filter(|p| &p["net"] == net && p["ref"].starts_with(letter));
            mine.map(|p| (p["ref"].to_string(), p["kind"].to_string())).collect()
        };
        let other = on(b);
        on(a).into_iter().filter(|(r, _)| other.contains_key(r)).map(|(_, k)| k).collect()
    }

    /// Resistance between two nets and its tolerance.
    fn ohm(&self, a: &str, b: &str) -> Option<(f64, f64)> {
        let all: Vec<(f64, f64)> = self.kind_of(a, b, 'R').iter().map(|k| self.value(k)).collect::<Option<_>>()?;
        let sum: f64 = all.iter().map(|r| 1.0 / r.0).sum();
        (!all.is_empty()).then(|| (1.0 / sum, all.iter().map(|r| r.1).fold(0.0, f64::max)))
    }
}

/// What one board has to carry, from the wiring lists.
#[derive(Default)]
struct Load {
    name: String,
    rail: String,
    fuses: BTreeMap<String, f64>,         // net behind a fuse -> A
    whole: BTreeMap<String, (f64, bool)>, // bridge for one load -> A, and whether it comes back through the other half
    halves: BTreeMap<String, Vec<f64>>,   // bridge as two switches to 0 V -> A of each
    logic: f64,
    switched: f64,
    solenoids: BTreeMap<String, f64>, // net behind a fuse -> A of all solenoids on it
    v12: f64,
    v5: f64,
    inputs: usize,
    currents: usize,
    watts: f64,
    box_c: f64,
    new_box_c: f64, // the same in the box of room.csv
}

/// Current of the solenoids of N02 by the page of the shop: 4.5 W at 24 V. The wiring list plans 0.8 A, see `rail_board.solenoids`.
fn solenoid_a(d: &Design) -> Option<f64> {
    let links = d.rows("inputs/links.csv");
    let page = links.iter().flat_map(|r| r.cells()).find(|c| c.contains("ITS-LS2924B") && c.contains("24VDC "));
    found(r"([\d.]+)W\b", page?).map(|w| num(&w) / FEED.1)
}

/// Surface of a box in mm that air reaches. Its back is on the machine.
fn free_m2(b: &[f64]) -> f64 {
    let (x, y, z) = (b[0] / 1000.0, b[1] / 1000.0, b[2] / 1000.0);
    2.0 * (x * y + y * z + x * z) - (x * z).max(y * z)
}

fn loads(d: &Design) -> Vec<Load> {
    let boxes = |table: &str| -> HashMap<String, f64> {
        d.rows(table).iter().map(|r| (r["rail"].into(), free_m2(&numbers(&r["box"], &['x'])))).collect()
    };
    let (old, new) = (boxes("Electrical/rails.csv"), boxes("../electronics/R1/room.csv"));
    let mut amps: HashMap<(String, String, String), f64> = HashMap::new();
    for rail in rails(d) {
        for w in d.rows(&list(&rail, "wires")).iter() {
            amps.insert((rail.clone(), w["wire"].into(), w["device"].into()), w.f("amps"));
        }
    }
    let pull = solenoid_a(d);
    let c = Circuit::new(d);
    let input = c.ohm("DI1", "D1L").zip(c.ohm("D1", "GND")).map_or(f64::NAN, |(a, b)| a.0 + b.0);
    let mut boards: BTreeMap<(String, String), Vec<Row>> = BTreeMap::new();
    for r in table(d, "use").iter() {
        boards.entry((r["rail"].into(), r["board"].into())).or_default().push(r.clone());
    }
    let mut out = vec![];
    for ((rail, nr), pins) in boards {
        let mut l = Load { name: format!("{rail} board {nr}"), rail: rail.clone(), ..Load::default() };
        let mut wires: BTreeMap<(String, String), Vec<&Row>> = BTreeMap::new();
        for p in &pins {
            wires.entry((p["wire"].into(), p["device"].into())).or_default().push(p);
        }
        for ((wire, device), pins) in &wires {
            let mut a = amps.get(&(rail.clone(), wire.clone(), device.clone())).copied().unwrap_or(0.0);
            let magnet = device.contains("solenoid");
            if magnet {
                a = pull.unwrap_or(a);
            }
            let bridge = |p: &&&Row| re(r"^[SL]\d[AB]$").is_match(&p["net"]);
            let relay: BTreeSet<String> = pins
                .iter()
                .filter(bridge)
                .filter(|p| &p["module"] == "RL8")
                .map(|p| p["net"][..2].to_string())
                .collect();
            let solenoid = pins.iter().any(|p| p["net"].starts_with("S24"));
            for p in pins.iter().filter(bridge) {
                if solenoid || &p["module"] == "DIO8" {
                    l.halves.entry(p["net"][..2].into()).or_default().push(a);
                }
            }
            if !solenoid {
                for b in &relay {
                    let both = ["A", "B"].iter().all(|h| pins.iter().any(|p| p["net"] == format!("{b}{h}")));
                    let x = l.whole.entry(b.clone()).or_default();
                    *x = (x.0.max(a), x.1 || both);
                }
                match relay.iter().next().map(|b| b.starts_with('S')) {
                    Some(true) => l.switched += a,
                    Some(false) => l.logic += a,
                    None => {}
                }
            }
            let nets: BTreeSet<&str> =
                pins.iter().map(|p| &p["net"]).filter(|n| re(r"^(L24|S24|V12|V5)[A-G]$").is_match(n)).collect();
            for n in nets {
                if magnet {
                    *l.solenoids.entry(n.into()).or_default() += a;
                }
                *l.fuses.entry(n.into()).or_default() += if relay.is_empty() || solenoid { a } else { 0.02 }; // a pump with a switch
            }
        }
        let sum = |k: &str| l.fuses.iter().filter(|f| f.0.starts_with(k)).map(|f| f.1).sum::<f64>();
        let five = pins.iter().any(|p| &p["variant"] == "M5"); // 5 V on the pins for 12 V
        l.v5 = sum("V5") + if five { sum("V12") } else { 0.0 } + 0.010 + 0.075; // sensor and all of 3.3 V, see ldo
        l.v12 = if five { 0.0 } else { sum("V12") };
        l.logic += sum("L24") + l.v5 * 5.2 / (FEED.1 * 0.8);
        l.switched += sum("S24") + l.v12 * 12.3 / (FEED.1 * 0.85);
        l.inputs = pins.iter().filter(|p| p["net"].starts_with("DI")).count();
        l.currents = pins.iter().filter(|p| p["net"].starts_with("AO")).count();
        let ptc: f64 = l.fuses.values().map(|a| a * a * PTC_OHM).sum();
        l.watts = ptc
            + bridges(&l).values().sum::<f64>()
            + (l.logic.powi(2) + l.switched.powi(2)) * PFET.0 * HOT
            + l.v5 * 5.2 * 0.25 // converters at 80 and 85 %: assumed, light load
            + l.v12 * 12.3 * 0.18
            + 0.15 // 3.3 V regulator
            + l.inputs as f64 * FEED.1.powi(2) / input
            + l.currents as f64 * 0.020 * 12.3 * 0.6;
        out.push(l);
    }
    let mut heat: HashMap<String, f64> = HashMap::new();
    out.iter().for_each(|l| *heat.entry(l.rail.clone()).or_default() += l.watts);
    for l in &mut out {
        let warm = |free: f64| AROUND_C + heat[&l.rail] / (BOX_K * free);
        (l.box_c, l.new_box_c) = (warm(old[&l.rail]), warm(new[&l.rail]));
    }
    out
}

/// Heat in each driver of a board.
fn bridges(l: &Load) -> BTreeMap<String, f64> {
    let mut out: BTreeMap<String, f64> = BTreeMap::new();
    let idle = FEED.1 * DRV.awake_a;
    for (b, (a, both)) in &l.whole {
        *out.entry(b.clone()).or_insert(idle) += a * a * (DRV.high + if *both { DRV.low } else { 0.0 }) * HOT;
    }
    for (b, v) in &l.halves {
        *out.entry(b.clone()).or_insert(idle) += v.iter().map(|a| a * a * DRV.low * HOT).sum::<f64>();
    }
    out
}

// --- does everything have its place? -------------------------------------------------------------------------------

/// Every used channel of the replaced modules, as (rail, slot, name) -> what it does.
fn signals(d: &Design) -> BTreeMap<(String, String, String), String> {
    let mut out = BTreeMap::new();
    for rail in rails(d) {
        for t in d.rows(&list(&rail, "terminals")).iter() {
            let c = num(&t["channel"]);
            let name = match &t["terminal"] {
                "DIO8" if c < 9.0 => "DI",
                "DIO8" => "DO",
                "RL8" if c < 9.0 => "RL",
                "RL8" => "DI",
                "AI8" => "AI",
                "AO8" => "AO",
                _ => continue,
            };
            if !["", "spare"].contains(&&t["use"]) {
                out.insert((rail.clone(), t["slot"].into(), format!("{name}{c}")), t["use"].to_string());
            }
        }
    }
    out
}

/// The part of `M2:RL1+` that names slot and channel.
fn old(r: &Row) -> Option<(String, String, String)> {
    let c =
        re(r"^M(\d+):([A-Z]+\d+)[+-]?$").captures(&r["old_terminal"]).map(|c| (c[1].to_string(), c[2].to_string()))?;
    Some((r["rail"].into(), c.0, c.1))
}

fn places(d: &Design) -> Vec<Finding> {
    let (use_, all) = (table(d, "use"), signals(d));
    let have: HashSet<_> = use_.iter().filter_map(old).collect();
    let lost: Vec<String> =
        all.keys().filter(|k| !have.contains(k)).map(|k| format!("{} slot {} {}", k.0, k.1, k.2)).collect();
    let mut seen: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    for r in use_.iter().filter(|r| &r["net"] != "VAC") {
        let pin = format!("{} board {} {} pin {}", &r["rail"], &r["board"], &r["socket"], &r["pin"]);
        seen.entry(pin).or_default().insert(format!("{} {} {}", &r["wire"], &r["device"], &r["device_end"]));
    }
    let twice: Vec<String> = seen.into_iter().filter(|p| p.1.len() > 1).map(|p| p.0).collect();
    // the feed that a stop cuts: outputs of the bridges S. What was switched from 24S+ must stay there
    let mut wrong = vec![];
    for r in use_.iter().filter(|r| re(r"^[SL]\d[AB]$").is_match(&r["net"]) && !r["old_terminal"].is_empty()) {
        let Some(k) = old(r) else { continue };
        let moves = re(r"(?i)winch|hoist|lift|solenoid|heater").is_match(&r["device"])
            && !re(r"(?i)\bfan\b").is_match(&r["device"]); // the fan of the oven cools it down after a stop
        if moves && r["net"].starts_with('L') {
            wrong.push(format!("{} {} {}", k.0, &r["device"], k.2));
        }
    }
    vec![
        none("rail_board.placed", "Signals of the replaced modules without a pin on R1", "signals", &lost, 3)
            .basis(format!("{} used channels in terminals*.csv against use.csv", all.len())),
        none("rail_board.twice", "Pins with two different wires", "pins", &twice, 3).basis("use.csv"),
        none(
            "rail_board.stop_feed",
            "Loads that move or heat, on an output that a stop does not cut",
            "outputs",
            &wrong,
            3,
        )
        .basis("names of the devices against the feed of the output: S is cut, L stays"),
    ]
}

/// Output of a channel in the words of setup.csv, worked out from the net of its pin.
fn code(net: &str, whole: bool) -> u32 {
    let b = net.as_bytes();
    let bridge = (b[0] == b'L') as u32 * 4 + (b[1] - b'1') as u32;
    let second = (b[2] == b'B') as u32;
    if whole { 0x20 + 0x10 * second + bridge } else { 0x10 + 2 * bridge + second }
}

fn setup(d: &Design) -> Vec<Finding> {
    let (use_, all) = (table(d, "use"), signals(d));
    let mut bad = vec![];
    let mut unwatched = vec![];
    let mut held = vec![];
    let mut silence = Worst::most();
    let mut here: BTreeSet<(String, u32)> = BTreeSet::new();
    let danger = |t: &str| {
        re(r"(?i)heater|chuck|pump|cooling|winch|hoist|lift|solenoid| up$| down$| brake$")
            .is_match(&t.replace("acuum pump", ""))
    };
    for s in table(d, "setup").iter() {
        let w: Vec<u32> = s["words"].split(' ').map(|x| u32::from_str_radix(x, 16).unwrap_or(0)).collect();
        let at = format!("{} board {}", &s["rail"], &s["board"]);
        let n = w.get(1).map_or(0, |x| x & 0xFF) as usize;
        if w[0] != 0x5231 || w.len() != 2 + 10 * n {
            bad.push(format!("{at}: length"));
            continue;
        }
        silence.see((w[1] >> 8) as f64 / 10.0, &at);
        let mine: Vec<&Row> = use_.iter().filter(|r| r["rail"] == s["rail"] && r["board"] == s["board"]).collect();
        let mut want: BTreeMap<(u32, usize), (u32, u32)> = BTreeMap::new();
        let mut names: BTreeMap<(u32, usize), String> = BTreeMap::new();
        for r in &mine {
            let Some(k) = old(r) else { continue };
            let c = (r["channel"].trim_start_matches(char::is_alphabetic).parse::<usize>().unwrap_or(1) - 1) % 8;
            let net = &r["net"];
            let pair = &r["module"] == "RL8"
                && !mine
                    .iter()
                    .any(|x| x["wire"] == r["wire"] && x["device"] == r["device"] && x["net"].starts_with("S24"))
                && &r["wire"] != "rail";
            let x = want.entry((r.f("address") as u32, c)).or_default();
            match net.trim_end_matches(char::is_numeric) {
                "DI" | "AI" => x.1 = num(&net[2..]) as u32,
                "AO" => x.0 = 0x40 + num(&net[2..]) as u32,
                "VAC" => x.1 = 0x40,
                "GND" => {}
                _ => x.0 = code(net, pair),
            }
            if re(r"^(RL|DO)").is_match(&k.2) {
                names.insert((r.f("address") as u32, c), all.get(&k).cloned().unwrap_or_default());
            }
        }
        for m in 0..n {
            let w = &w[2 + 10 * m..12 + 10 * m];
            let address = w[0] & 0xFF;
            let line = mine.iter().find(|r| r.f("address") as u32 == address).map_or("?", |r| &r["line"]);
            if !here.insert((line.into(), address)) {
                bad.push(format!("{at}: address {address} twice on line {line}"));
            }
            for c in 0..8 {
                let (o, i) = want.get(&(address, c)).copied().unwrap_or_default();
                if (o << 8 | i) != w[1 + c] {
                    bad.push(format!("{at}: address {address} channel {}", c + 1));
                }
                if let Some(name) = names.get(&(address, c)) {
                    match (danger(name), w[9] >> c & 1 == 1) {
                        (true, false) => unwatched.push(format!("{at}: {name}")),
                        (false, true) => held.push(format!("{at}: {name}")),
                        _ => {}
                    }
                }
            }
        }
    }
    let kinds = ["DIO8", "RL8", "AI8", "AO8"];
    for r in d.rows("Control/address.csv").iter().filter(|r| kinds.contains(&&r["module"])) {
        if !here.contains(&(r["line"].into(), r.f("address") as u32)) {
            bad.push(format!("{} {} address {} answers nowhere", &r["rail"], &r["module"], &r["address"]));
        }
    }
    let said = std::fs::read_to_string(d.path("Control/bus.py")).unwrap_or_default();
    let same = said
        .contains(r"DANGER = r'heater|chuck|(?<!vacuum )pump|cooling|winch|hoist|lift|solenoid| up$| down$| brake$'");
    if !same {
        unwatched.push("the word list DANGER in bus.py is another one now".into());
    }
    let dead = scan(d).3;
    vec![
        none(
            "rail_board.setup",
            "Channels whose setting does not lead to the pin of their wire, and addresses that nobody answers",
            "faults",
            &bad,
            3,
        )
        .basis("setup.csv decoded and compared with use.csv and Control/address.csv"),
        none(
            "rail_board.watched",
            "Dangerous outputs that stay on when the control computer stops",
            "outputs",
            &unwatched,
            3,
        )
        .basis("names of the channels in terminals*.csv, the words that Control/bus.py uses"),
        none(
            "rail_board.holds",
            "Other outputs, such as a vacuum valve, that R1 would drop by itself",
            "outputs",
            &held,
            3,
        )
        .basis("the same names"),
        most(
            "rail_board.silence_off",
            "Longest time a dangerous output stays on after the last call",
            silence.value(),
            "s",
            3.0,
        )
        .worst(silence.at.clone())
        .basis("high byte of word 1 in setup.csv. The control program itself orders 3 s at most"),
        least(
            "rail_board.silence_margin",
            "That time over one round of the fullest line while all its other modules are dead",
            silence.value().map(|s| s * 1000.0 / dead),
            "x",
            1.0,
        )
        .worst(format!("{dead:.0} ms for a round"))
        .basis("each call of a module counts. A dead one is asked three times and waited for 20 ms each time, Control/modbus.py")
        .note("Below 1 a gripper or a brake would drop because of a fault somewhere else on the line."),
    ]
}

// --- bus -----------------------------------------------------------------------------------------------------------

/// Time for one round of the fullest line in ms and its name, the longest wait for the first five characters of an answer, and a round
/// in which only one module still answers.
fn scan(d: &Design) -> (f64, String, f64, f64) {
    let char_ms = 10.0 / 115.2; // 8 bits, start and stop
    let pause = 1.75; // Modbus: end of a question
    let think = 1.0; // the program looks once each millisecond
    let ask = |q: f64, a: f64| (q + a) * char_ms + pause + think;
    let mut lines: BTreeMap<String, f64> = BTreeMap::new();
    let mut count: BTreeMap<String, usize> = BTreeMap::new();
    for r in d.rows("Control/address.csv").iter() {
        *count.entry(r["line"].into()).or_default() += 1;
        let ms = match &r["module"] {
            "DIO8" | "RL8" => ask(8.0, 6.0) + 2.0 * ask(8.0, 8.0), // read the inputs, renew two outputs
            "AI8" => ask(8.0, 21.0),
            "AO8" => ask(25.0, 8.0),
            _ => ask(8.0, 21.0) + 5.0, // stays bought: the answer time is assumed
        };
        *lines.entry(r["line"].into()).or_default() += ms + 1.0; // and the computer needs a moment
    }
    let mut w = Worst::most();
    lines.into_iter().for_each(|(l, t)| w.see(t, format!("line {l}")));
    let others = count.into_values().max().unwrap_or(1) as f64 - 1.0;
    (w.v, w.at, (25.0 + 5.0) * char_ms + pause + think, others * 3.0 * (25.0 * char_ms + 20.0) + 20.0)
}

fn bus(d: &Design) -> Vec<Finding> {
    let (round, line, first, _) = scan(d);
    let v = Circuit::new(d).ohm("TERM", "BPB").map(|r| r.0 * 120.0 / (r.0 + 120.0));
    // THVD1400: 2 V into 100 Ohm and 1.5 V into 54 Ohm at 3.3 V supply, a line in between. The receiver needs 0.2 V
    let swing = v.map(|r| (1.5 + (r - 54.0) * 0.5 / 46.0) / 0.2);
    vec![
        most("rail_board.bus_round", "Time to ask all modules of the fullest line once", round, "ms", 500.0)
            .worst(line)
            .basis("Modbus RTU at 115,200 baud, 10 bits, 1.75 ms pause, answer within 1 ms after it"),
        most("rail_board.answer", "Time until the first five characters of an answer are there", first, "ms", 20.0)
            .basis("limit: time-out of the port in Control/modbus.py")
            .note("A USB adapter that collects characters for 16 ms, as many do when new, uses up nearly all of it. Set it to 1 ms."),
        least("rail_board.bus_swing", "Voltage of the driver on a line with 120 and 100 Ohm at its ends, over what a receiver needs", swing, "x", 5.0)
            .basis("THVD1400 data sheet, least values. TIA-485: 0.2 V at the receiver")
            .note("Limit: choice, for long lines and noise."),
        missing("rail_board.bus_24V", "Does the bus survive 24 V on its wires for minutes?", "nSMD005 in both wires, SM712 behind them", "The fuses need up to seconds to open while the arrester takes 24 V minus 13 V. No data sheet says whether it survives. Try it on the first board."),
    ]
}

// --- current and heat ------------------------------------------------------------------------------------------------

/// Current that the fuse in front of a net holds for ever at `c` degrees.
fn hold(net: &str, c: f64) -> f64 {
    let t = if net.starts_with("V12") { PTC2_HOLD } else { PTC_HOLD };
    let i = t.windows(2).position(|p| c <= p[1].0).unwrap_or(t.len() - 2);
    let (a, b) = (t[i], t[i + 1]);
    a.1 + (c - a.0) * (b.1 - a.1) / (b.0 - a.0)
}

/// IPC-2221, outer layer of 35 µm: current in A for a track of `mm` that gets `k` warmer.
fn track_k(amps: f64, mm: f64) -> f64 {
    let mils2 = mm * 0.035 / 0.000_645_16;
    (amps / (0.048 * mils2.powf(0.725))).powf(1.0 / 0.44)
}

fn supply(d: &Design, all: &[Load]) -> Vec<Finding> {
    let (mut fuse, mut pin, mut fet, mut copper, mut drop) =
        (Worst::most(), Worst::most(), Worst::most(), Worst::most(), Worst::most());
    let paths = table(d, "made/paths");
    let track = |net: &str| {
        paths.iter().find(|p| &p["net"] == net).map(|p| (p.f("narrowest_mm"), p.f("length_mm"), p.f("holes")))
    };
    let mut pulled = Worst::most();
    let mut blind = vec![];
    for l in all {
        l.fuses
            .iter()
            .for_each(|(n, a)| fuse.see(a / hold(n, l.box_c), format!("{} {n}, {a:.2} A at {:.0} °C", l.name, l.box_c)));
        l.solenoids
            .iter()
            .for_each(|(n, a)| pulled.see(a / hold(n, l.box_c), format!("{} {n}, {a:.2} A at {:.0} °C", l.name, l.box_c)));
        let mut flows: Vec<(String, f64)> = l.fuses.iter().map(|(n, a)| (n.clone(), *a)).collect();
        for (n, a) in [("L24IN", l.logic), ("S24IN", l.switched)] {
            pin.see(a, format!("{} {n}", l.name));
            fet.see(l.box_c + a * a * PFET.0 * HOT * PFET.1, format!("{} {n}, {a:.1} A", l.name));
            flows.push((n.into(), a));
        }
        l.whole.iter().for_each(|(b, a)| flows.push((format!("{b}A"), a.0)));
        for (n, a) in flows {
            let Some((mm, long, _)) = track(&n) else {
                blind.push(n);
                continue;
            };
            copper.see(track_k(a, mm), format!("{} {n}, {a:.2} A through {mm} mm", l.name));
            if n.starts_with("L24") && n != "L24IN" {
                let ohm = PFET.0 * HOT + PTC_OHM + 0.0005 * long / mm; // 35 µm: 0.5 mOhm for each square
                drop.see(a * ohm / FEED.1 * 100.0, format!("{} {n}", l.name));
            }
        }
    }
    let (fuse_v, copper_v) = (fuse.value(), if blind.is_empty() { copper.value() } else { None });
    vec![
        most("rail_board.fuse", "Current of a fuse over what it holds for ever in its warm box", fuse_v, "x", 1.0)
            .worst(fuse.at)
            .basis("amps of wires*.csv, SMD1812B110TF/33 data sheet, table over the temperature"),
        most("rail_board.solenoids", "The same for the solenoids of N02 alone, all eight of a rail on at once", pulled.value(), "x", 1.0)
            .worst(pulled.at)
            .basis("ITS-LS2924B-D-24VDC: 4.5 W at 24 V on the page of the seller, https://www.rapidonline.com/catalogue/product/50-6092. Four behind each fuse")
            .note("The wiring list plans its wires for 0.8 A each, four times as much. Nobody has measured one yet. The list of the machine also wants 48 V for 0.1 s to pull it in, and the rail has only 24 V."),
        most("rail_board.feed_pin", "Current through one pin of the feed plug J1", pin.value(), "A", PIN_A)
            .worst(pin.at)
            .basis("sum of the wires and of both converters. 3025WVS drawing and Molex 43030: 5 A"),
        most("rail_board.reverse_heat", "Junction of the transistor against wrong polarity", fet.value(), "°C", PFET.2)
            .worst(fet.at)
            .basis("T = box + I²·R·1.5·75 K/W, UT4421G")
            .note("The maker measures 75 K/W for 10 s. For ever it is somewhat more: NO DATA."),
        most("rail_board.copper", "Warming of the narrowest track that carries a load", copper_v, "K", 20.0)
            .worst(copper.at)
            .basis("IPC-2221: I = 0.048·ΔT^0.44·A^0.725, 35 µm, made/paths.csv"),
        most("rail_board.voltage_drop", "Voltage lost on the board on the way to a sensor or valve", drop.value(), "%", 3.0)
            .worst(drop.at)
            .basis("transistor, fuse and track against 24 V. Limit as for the wires"),
    ]
}

fn heat(c: &Circuit, all: &[Load]) -> Vec<Finding> {
    let (mut drv, mut warm, mut buck, mut coil) = (Worst::most(), Worst::most(), Worst::most(), Worst::most());
    let limit = c.ohm("SENS1", "GND").zip(c.ohm("V33", "VREF").zip(c.ohm("VREF", "GND")));
    let limit = limit.map(|(s, (a, b))| V33.1 * b.0 / (a.0 + b.0) / (DRV_SENSE_X * s.0));
    let (mut chop, mut small, mut drv_small) = (Worst::least(), Worst::most(), Worst::most());
    let l_h = c.value("IND").map(|v| v.0 * COIL.1);
    for l in all {
        warm.see(l.box_c, format!("{}, {:.1} W", l.name, l.watts));
        small.see(l.new_box_c, format!("{}, {:.1} W", l.name, l.watts));
        for (b, w) in bridges(l) {
            drv.see(l.box_c + w * DRV.k_w, format!("{} {b}, {w:.2} W", l.name));
            drv_small.see(l.new_box_c + w * DRV.k_w, String::new());
        }
        for (b, (a, _)) in &l.whole {
            limit.iter().for_each(|i| chop.see(i / a, format!("{} {b}, {a:.2} A", l.name)));
        }
        for (v, a) in [(5.2, l.v5), (12.3, l.v12)] {
            let duty = v / FEED.1;
            let w = a * a * BUCK_LOW_OHM * duty + 0.5 * FEED.1 * a * 20e-9 * BUCK_KHZ * 1e3 * 1.5 + 0.002 * FEED.1;
            buck.see(l.box_c + w * BUCK_KW, format!("{} {v} V, {a:.2} A", l.name));
            let ripple = l_h.map(|h| v * (1.0 - v / FEED.2) / (h * BUCK_KHZ * 1e3));
            ripple.iter().for_each(|r| coil.see(a + r / 2.0, format!("{} {v} V, {a:.2} A", l.name)));
        }
    }
    let box_most = warm.value();
    let ma33 = MCU_MOST_MA + V33.2 / 54.0 * 1000.0 + 5.0; // the driver of the bus never lets go, and 5 mA for the rest
    // LMR14030: 0.735 to 0.765 V at its feedback pin. Three resistors from there to 0 V
    let low: Option<Vec<(f64, f64)>> =
        [("FB5A", "FB5B"), ("FB5B", "FB5C"), ("FB5C", "GND")].iter().map(|(a, b)| c.ohm(a, b)).collect();
    let five = low.zip(c.ohm("FB5A", "V5")).map(|(low, high)| {
        let v = |fb: f64, t: f64| {
            fb * (1.0 + high.0 * (1.0 + t * high.1) / low.iter().map(|r| r.0 * (1.0 - t * r.1)).sum::<f64>())
        };
        (v(0.765, 1.0) - 5.0).max(5.0 - v(0.735, -1.0))
    });
    let ldo = box_most.map(|t| t + (5.3 - V33.0) * ma33 / 1000.0 * LDO_KW);
    vec![
        most("rail_board.box", "Air in the warmest rail box with its boards", box_most, "°C", 60.0)
            .worst(warm.at)
            .basis("40 °C around it (IEC 60204-1), ΔT = P/(5.5 W/m²K · free surface), box of rails.csv")
            .note("Closed box without the heat of the modules that stay bought. 60 °C: the fuses hold only 0.73 A there."),
        most("rail_board.new_box", "The same in the smaller boxes of room.csv, if they are closed", small.value(), "°C", 60.0)
            .worst(small.at)
            .basis("the same with the box of electronics/R1/room.csv")
            .note(format!("The hottest driver then comes to {:.0} °C, 125 °C are allowed. Cure: 0.1 m² of free surface, for example 60 x 200 x 240 mm, or openings below and above.", drv_small.value().unwrap_or(0.0))),
        most("rail_board.driver_heat", "Junction of the hottest output driver", drv.value(), "°C", DRV.most_c)
            .worst(drv.at)
            .basis("T = box + (I²·(R high + R low)·1.5 + 24 V · 10 mA)·41.1 K/W, DRV8870 most values")
            .note("41.1 K/W holds for the maker's test board of the same size of copper."),
        least("rail_board.drive_reserve", "Current limit of a driver over the largest load on it", chop.value(), "x", 1.25)
            .worst(chop.at)
            .basis("I = VREF/(10·R) from netlist.csv against wires*.csv")
            .note("The current at the start of a motor is higher and is cut to this limit. Whether the winches and pumps start with it: NO DATA."),
        most("rail_board.converter_heat", "Junction of the hotter converter chip", buck.value(), "°C", 125.0)
            .worst(buck.at)
            .basis("I²·R·D + ½·V·I·t·f with 20 ns (assumed) + own current, 42.5 K/W, LMR14030"),
        most("rail_board.five_volts", "Farthest that the 5 V for sensors and for the processor can be from 5 V", five, "V", 0.25)
            .basis("LMR14030 0.735 to 0.765 V, resistors 0.1 and 1 % from netlist.csv. Limit: 4.75 to 5.25 V in the data sheet of the vacuum sensor"),
        most("rail_board.coil", "Highest current in a coil", coil.value(), "A", COIL.0)
            .worst(coil.at)
            .basis("I + ½·V·(1−D)/(L·f), L 20 % low, 400 kHz, 28.8 V. FXL0630-100 saturates at 4.9 A"),
        most("rail_board.regulator_heat", "Junction of the 3.3 V regulator while the bus driver never rests", ldo, "°C", 125.0)
            .basis(format!("(5.3 − 3.25) V · {ma33:.0} mA · 231 K/W, TLV755P")),
    ]
}

// --- inputs and analog -------------------------------------------------------------------------------------------------

/// SN74HC165: thresholds between 2 V and 4.5 V supply.
fn threshold(v: f64, at2: f64, at45: f64) -> f64 {
    at2 + (v - 2.0) / 2.5 * (at45 - at2)
}

fn inputs(c: &Circuit) -> Vec<Finding> {
    let part = |t: f64| {
        c.ohm("DI1", "D1L").zip(c.ohm("D1", "GND")).map(|(a, b)| (a.0 * (1.0 - t * a.1), b.0 * (1.0 + t * b.1)))
    };
    let k = |t: f64| part(t).map(|(a, b)| b / (a + b));
    let on = k(-1.0).map(|k| threshold(V33.2, 1.5, 3.15) / k + LED_V.1);
    let low = threshold(V33.0, 0.5, 1.35);
    let off = k(1.0).map(|k| low / k + LED_V.0);
    let leak = part(1.0).map(|p| low / p.1 * 1000.0);
    let sensor = FEED.1 * 0.9 - 3.5;
    // Supply of the processor when 28.8 V sits on every input: what comes through the diodes has to be used up by the processor
    let measure = c.ohm("AI1", "M1").zip(c.ohm("M1", "GND")).map(|(a, b)| (a.0 * (1.0 - a.1), b.0 * (1.0 + b.1)));
    let mut lifted = Worst::most();
    for v in ["N", "M"] {
        let sockets = c.pins.iter().filter(|p| p["ref"].starts_with('J') && p["variants"].split(' ').any(|x| x == v));
        let nets: BTreeSet<&str> = sockets.map(|p| &p["net"]).collect();
        let count = |n: &str| nets.iter().filter(|x| x.starts_with(n)).count() as f64;
        let (switches, analog) = (count("DI"), count("AI"));
        if let Some(((a, b), (p, q))) = part(1.0).zip(measure) {
            let (open, inner) = ((FEED.2 - LED_V.0) * b / (a + b), a * b / (a + b));
            let amps =
                switches * (open - 0.6) / inner + analog * ((FEED.2 - 0.6) / p - 0.6 / q) - MCU_LEAST_MA / 1000.0;
            let volts = amps / (switches / inner + analog * (1.0 / p + 1.0 / q));
            lifted.see(volts.max(V33.2), format!("board {v} with {switches} inputs and {analog} analog inputs"));
        }
    }
    let safe = part(1.0)
        .map(|(a, b)| (MCU_MOST_V + 0.6 + a * b / (a + b) * MCU_LEAST_MA / 1000.0 / 32.0) * (a + b) / b + LED_V.0);
    // the lamps of the feeds have the same resistor, but nothing behind it
    let lamp = c.ohm("L24", "LL").map(|(r, t)| r * (1.0 - t));
    let watts = part(1.0).zip(lamp).map(|((a, b), l)| {
        let v = FEED.2 - LED_V.0;
        (v * v / l).max(v * v / (a + b).powi(2) * a)
    });
    let watts = watts.zip(measure).map(|(w, (a, _))| w.max((FEED.2 - V33.1 - 0.6).powi(2) / a)); // 24 V on an analog input
    let filter = part(-1.0).zip(c.value("C100N")).map(|((a, b), f)| 2.2 * a * b / (a + b) * f.0 * 1000.0);
    vec![
        most("rail_board.input_on", "Voltage from which every input reads 1", on, "V", sensor)
            .basis("resistors 1 %, lamp 2.4 V, SN74HC165 at 3.35 V. Limit: 24 V less 10 %, less the 3.5 V that IEC 60947-5-2 lets a sensor lose")
            .note("IEC 61131-2 type 1 asks for 15 V."),
        least("rail_board.input_off", "Voltage up to which every input reads 0", off, "V", 5.0)
            .basis("the same with the other tolerances, lamp 1.5 V (assumed). Limit: IEC 61131-2 type 1"),
        least("rail_board.input_leak", "Current that a switched-off sensor may leak before the input leaves its 0", leak, "mA", 0.5)
            .basis("0.93 V at the lower resistor. Limit: IEC 60947-5-2 allows a sensor with three wires 0.5 mA"),
        most("rail_board.input_heat", "Heat in the resistor of an input, an analog input or a lamp at 28.8 V over what it bears for ever", watts.map(|w| w / 0.1), "x", 1.0)
            .basis("(28.8 V − 1.5 V)² over the resistor. 0603WAF and RT0603 data sheets: 0.1 W up to 70 °C")
            .note("The lamps of the two feeds are the worst. At 24 V they get 0.06 W."),
        most("rail_board.input_filter", "Pulse that the filter of an input still swallows", filter, "ms", 1.0)
            .basis("2.2·R·C. Then the program wants four equal readings 1 ms apart"),
        most("rail_board.lift", "Supply of the processor when all inputs of a board sit at 28.8 V", lifted.value(), "V", MCU_MOST_V)
            .worst(lifted.at)
            .basis("current through the input diodes of SN74HC165 and the clamps of the analog inputs against the least current of the processor")
            .note(format!("Up to {:.1} V at the 32 inputs of board N the processor stays inside its range.", safe.unwrap_or(0.0))),
    ]
}

/// Current in A of an output into a load. `r`: N to 0 V, N to H, P to AO, PWM to P. The amplifier holds N and P at the same voltage.
fn source(r: [f64; 4], shunt: f64, volts: f64, load: f64) -> f64 {
    let (a, b) = (r[1] / r[0], r[2] / r[3]);
    let k = (1.0 + a) / (1.0 + b);
    let up = k * b * volts / shunt + b * volts / ((1.0 + b) * r[2]);
    up / (1.0 / load - (k - 1.0) / shunt + b / ((1.0 + b) * r[2])) / load
}

/// How far the four resistors of an output can shift its current when each of them is wrong by the share `by`.
fn four(c: &Circuit, by: impl Fn(&str, &str) -> Option<f64>) -> Option<f64> {
    let nets = [("N1", "GND"), ("N1", "H1"), ("P1", "AO1"), ("PWM1", "P1")];
    let shunt = c.ohm("H1", "AO1")?.0;
    let r: Vec<f64> = nets.iter().map(|(a, b)| c.ohm(a, b).map(|r| r.0)).collect::<Option<_>>()?;
    let t: Vec<f64> = nets.iter().map(|(a, b)| by(a, b)).collect::<Option<_>>()?;
    let amps = |m: u32| {
        let r = std::array::from_fn(|i| r[i] * (1.0 + if m >> i & 1 == 1 { t[i] } else { -t[i] }));
        source(r, shunt, 0.020 * shunt, ACTUATOR_OHM)
    };
    let right = source(std::array::from_fn(|i| r[i]), shunt, 0.020 * shunt, ACTUATOR_OHM);
    Some((0..16).map(|m| (amps(m) / right - 1.0).abs()).fold(0.0, f64::max))
}

/// Small actuators whose setpoint and position do not go through the same board, so through the same processor.
fn apart(d: &Design) -> Vec<String> {
    let mut on: BTreeMap<(String, String), [BTreeSet<String>; 2]> = BTreeMap::new();
    for r in table(d, "use").iter() {
        let i = ["AO", "AI"].iter().position(|n| r["net"].starts_with(n));
        if let Some(i) = i {
            on.entry((r["rail"].into(), r["device"].into())).or_default()[i].insert(r["board"].into());
        }
    }
    on.into_iter().filter(|(_, [out, back])| !out.is_empty() && out != back).map(|((_, n), _)| n).collect()
}

fn analog(d: &Design, c: &Circuit) -> Vec<Finding> {
    let divider = c.ohm("AI1", "M1").zip(c.ohm("M1", "GND"));
    let shunt = c.ohm("AI7", "B7");
    let sense = c.ohm("H1", "AO1");
    let ratio = divider.map(|(a, b)| (a.0 + b.0) / b.0); // voltage at the plug over that at the processor
    let lsb = ratio.map(|r| V33.1 * r / 4095.0);
    let inner = divider.map(|(a, b)| a.0 * b.0 / (a.0 + b.0));
    let behind = c.ohm("N1", "GND").zip(c.ohm("N1", "H1")).map(|(a, b)| a.0 * b.0 / (a.0 + b.0)); // what an input of the LM358 sees
    let clamp = c.kind_of("M1", "V33", 'D').first().and_then(|k| c.parts.iter().find(|r| &r["kind"] == k));
    let clamp = clamp.and_then(|r| found(r"([\d.]+) nA", &r["what"])).map(|n| 2.0 * num(&n)); // its curve of most values: twice as much at 60 °C
    // V at the plug that a leakage at the pin looks like
    let leak = |pin: f64| clamp.zip(inner.zip(ratio)).map(|(d, (r, k))| (pin + d) * 1e-9 * r * k);
    // Setpoint and position in per cent of the stroke at its far end, 20 K after the calibration at both ends. The actuator goes to
    // (I − 4 mA)/16 mA and says it as 0 to 3.3 V. So 1 % more current is 20/16 % more way.
    let far = 20.0 / 16.0;
    let split = apart(d);
    // The reference of the processor makes the current and measures the position. If it says d too much, the current is too large by d,
    // the actuator goes too far, and the same reference makes the reading smaller by d again: both parts have opposite signs and meet
    // in the same chip. What is left comes from the 4 mA, which the position does not have: d · 4/16. It counts in full for an
    // actuator whose position is read by another board, and in `current_in` and `current_out`.
    let reference = |x: f64| {
        let place = (20.0 * (1.0 + x) - 4.0) / 16.0;
        if split.is_empty() { (place / (1.0 + x) - 1.0).abs() } else { place * (1.0 + x) - 1.0 }
    };
    let warm = |a: &str, b: &str| c.per_k(a, b).map(|t| t * 20.0);
    let parts: Option<Vec<(&str, f64)>> = (|| {
        Some(vec![
            ("the four resistors of the output", four(c, warm)? * far),
            ("leakage of the pin and its clamp", leak(PIN_NA.0)? / 3.3),
            ("bends of the converter", 3.0 * lsb? / 3.3),
            ("resistor that measures the current", warm("H1", "AO1")? * far),
            ("divider of the input", warm("AI1", "M1")?),
            ("reference", reference(50e-6 * 20.0) + reference(0.001)),
            ("steps of the output", 0.5 * 33.0 / 4096.0 / 16.0),
            ("LM358", (7e-6 * 20.0 + 10e-12 * 20.0 * behind?) * 2.0 / (0.016 * sense?.0)),
        ])
    })();
    let sum = parts.as_ref().map(|v| v.iter().map(|x| x.1).sum::<f64>() * 100.0);
    // The control moves the setpoint until the position reads right. What the reading itself says wrong stays, and here the reference counts in full.
    let read = leak(PIN_NA.0)
        .zip(lsb)
        .zip(warm("AI1", "M1"))
        .map(|((l, lsb), w)| (l / 3.3 + 3.0 * lsb / 3.3 + w + 50e-6 * 20.0 + 0.001) * 100.0);
    let program = d.text("Control/bus.py");
    let reach = found(r"(?m)^DRIFT = ([\d.]+)", &program).map(|x| 100.0 * num(&x));
    let rss = parts.as_ref().map_or(0.0, |v| v.iter().map(|x| x.1 * x.1).sum::<f64>().sqrt() * 100.0);
    let mut shares: Vec<&(&str, f64)> = parts.iter().flatten().collect();
    shares.sort_by(|a, b| b.1.total_cmp(&a.1));
    let shares: Vec<String> = shares.iter().map(|(n, x)| format!("{n} {:.2}", x * 100.0)).collect();
    let whole = divider.zip(lsb.zip(leak(PIN_NA.1))).zip(shunt).map(|((v, (lsb, leak)), s)| {
        // in per cent of 2 V, the voltage of 20 mA
        v.0.1 * 100.0 + s.1 * 100.0 + 0.62 + 0.12 + (6.5 * lsb + leak) / 2.0 * 100.0
    });
    // the program takes the divider beside the shunt out again, with the number that it knows
    let core = d.text("../electronics/R1/core/src/analog.rs");
    let known = found(r"DIVIDER: u32 = ([\d_]+)", &core).map(|x| num(&x.replace('_', "")));
    let beside = divider.zip(shunt).zip(known).map(|(((a, b), s), known)| {
        let both = |r: f64| s.0 * r / (s.0 + r);
        (both(a.0 + b.0) / both(known) - 1.0).abs() * 100.0
    });
    let whole = whole.zip(beside).map(|(a, b)| a + b);
    // output: reference, LM358 (7 mV and 50 nA at 25 °C, 7 µV/K and 10 pA/K up to 60 °C) over the shunt, four resistors of the source, sense resistor
    let amp = behind.map(|r| 7e-3 + 7e-6 * 35.0 + (50e-9 + 10e-12 * 35.0) * r);
    let out = sense
        .zip(amp)
        .zip(four(c, |a, b| c.ohm(a, b).map(|r| r.1)))
        .map(|((s, amp), four)| 0.62 + 0.12 + (amp * 2.0 / (s.0 * 0.020) + four + s.1) * 100.0);
    let loop_v = shunt.map(|s| FEED.1 * 0.9 - 0.020 * (s.0 + PTC_OHM) - 0.3);
    let room = sense.map(|s| 12.3 * 0.97 - 2.0 - 0.9 - 0.8 - 0.020 * s.0); // LM358 2 V below its supply, transistor 0.9 V, diode 0.8 V
    let npn = sense.map(|_| (12.3 * 1.03 - 0.020 * 100.0 - 0.8) * 0.0206 * NPN.0 + 50.0);
    vec![
        most("rail_board.analog_drift", "Setpoint and position of a small actuator apart, 20 K after its calibration, all tolerances added", sum, "%", reach.unwrap_or(0.0))
            .worst(if split.is_empty() { shares.join(", ") } else { format!("read by another board: {}", split.join(", ")) })
            .basis("most values of the data sheets: resistors 25 ppm/K, STM32G070 3 steps and 70 nA, BAV199 10 nA at 60 °C, 250 Ohm in the actuator. Limit: DRIFT of Control/bus.py, so far does the control move the setpoint until the position reads right")
            .note(format!("Added as squares it is {rss:.2} %. The reference cancels but for a quarter. Control/test_drift.py proves the correction with 1.2 %. The bought modules give no figure for this.")),
        most("rail_board.analog_read", "Position of a small actuator read wrong, 20 K after its calibration, all tolerances added", read, "%", 0.6)
            .basis("leakage, converter, divider and reference as above. Limit: 0.3 mm of 50 mm, which Control/bench.py allows when a person measures the way")
            .note("Nothing corrects this. The bench test measures every actuator with a caliper and refuses it above the limit."),
        most("rail_board.current_in", "Error of a 4 to 20 mA input without calibration, at 20 mA", whole, "%", 2.5)
            .basis("divider, shunt, reference 7.5 mV of 1.212 V, converter 6.5 steps, leakage of 160 nA. Limit: class 2.5 of pressure gauges, choice"),
        most("rail_board.current_out", "Error of a current output without calibration, at 20 mA", out, "%", 2.5)
            .basis("reference, LM358 7 mV and 50 nA at 25 °C with its drift up to 60 °C, five resistors 0.1 %, 250 Ohm. Same limit"),
        least("rail_board.loop_voltage", "Voltage left for a transmitter at 20 mA", loop_v, "V", 12.0)
            .basis("24 V less 10 %, shunt, fuse and transistor. Limit: usual transmitters, none of the chosen ones was read for it"),
        least("rail_board.output_reach", "Voltage a current output still gives at 20 mA", room, "V", 0.020 * ACTUATOR_OHM)
            .basis("12.3 V less 3 %, LM358, transistor, diode, resistor. Limit: 250 Ohm, the usual input for 4 to 20 mA")
            .note("The input resistance of the actuators: NO DATA."),
        most("rail_board.output_short", "Junction of the transistor of a current output that is shorted to 0 V for ever", npn, "°C", NPN.1)
            .basis("(V12 − 2 V − diode)·20.6 mA·417 K/W at 50 °C, PBSS4140T data sheet"),
    ]
}

// --- faults of wiring ----------------------------------------------------------------------------------------------------

fn abuse(c: &Circuit, all: &[Load]) -> Vec<Finding> {
    // a winch lets its rope down and turns into a generator, or its bridge opens: the coil empties into the capacitors
    let farad = c.value("C10U").map(|v| v.0 * 0.4); // ceramic at 24 V keeps about 40 %
    let count = c.pins.iter().filter(|p| &p["net"] == "S24" && &p["kind"] == "C10U").count() as f64;
    let mut amps = Worst::most();
    all.iter().for_each(|l| l.whole.iter().for_each(|(b, a)| amps.see(a.0, format!("{} {b}", l.name))));
    let bump = farad.zip(amps.value()).map(|(f, a)| (FEED.2.powi(2) + 0.010 * a * a / (f * count)).sqrt().min(CLAMP_V));
    let i = 8.0; // the fuse opens within 0.5 s at 8 A
    let wire = (115.0f64 * 0.25).powi(2) / (i * i * 0.5);
    // pins of one socket that touch each other, across too: 1 to n in one row, n + 1 to 2n in the other
    let mut beside = vec![];
    let place = |p: &Row| {
        let (i, n) = (p.f("pin") as i32 - 1, num(p["kind"].trim_start_matches("J2x")) as i32);
        (i / n, i % n)
    };
    let sockets: Vec<&Row> =
        c.pins.iter().filter(|p| p["kind"].starts_with("J2x") && !p["pin"].starts_with('T')).collect();
    for a in sockets.iter().filter(|p| p["net"].starts_with("V5")) {
        for b in sockets.iter().filter(|b| b["ref"] == a["ref"] && re("^[LS]").is_match(&b["net"])) {
            let ((r, k), (s, m)) = (place(a), place(b));
            if (r - s).abs() <= 1 && (k - m).abs() <= 1 {
                beside.push(format!("{} pins {} and {}", &a["ref"], &a["pin"], &b["pin"]));
            }
        }
    }
    vec![
        most("rail_board.switch_off", "Highest voltage on the feed when a motor is switched off", bump, "V", DRV.most_v)
            .worst(amps.at)
            .basis("½·L·I² into the capacitors with 10 mH (assumed), and never above the 42.1 V of SMBJ26A. DRV8870 bears 45 V")
            .note("A relay contact burns. This bridge takes the current back through its own diodes. A heavy load that drives a winch backwards for long: NO DATA."),
        least("rail_board.short_wire", "Heat that a signal wire of 0.25 mm² bears over the heat until the fuse opens", wire, "x", 2.0)
            .basis("I²·t: IEC 60364-4-43 with k = 115 against 8 A for 0.5 s, SMD1812B110TF/33"),
        none("rail_board.beside", "Pins with 5 V beside a pin with 24 V", "pairs", &beside, 3)
            .basis("rows of the sockets, netlist.csv. TLV755P: more than 6.5 V on its input destroys it, and the processor may follow")
            .note("If 24 V meets 5 V at the far end of a cable, the 5 V side of the board is lost all the same. A clamp and a second fuse would cure it: next version."),
        missing("rail_board.surge", "Does the board pass the tests for burst, surge, touch and radio waves?", "IEC 61131-2 / IEC 61000-6-2 and -6-4", "Arresters on both feeds and on the bus, 8 kOhm in front of the inputs, a whole plane of 0 V. Only a test laboratory can answer it."),
        missing("rail_board.loop", "Are both converters stable with their coil and capacitors?", "LMR14030 data sheet: its curves are for other parts", "Look at the output with a load that jumps, on the first board."),
    ]
}

// --- can it be bought, made and fitted? ---------------------------------------------------------------------------------------

/// The files for the board maker, drawn and compared with the list of nets.
fn copper(d: &Design, c: &Circuit) -> Finding {
    let layers = ["top_copper", "inner1_ground", "inner2_supply", "bottom_copper"];
    let board = gerber::read(d, &format!("{R1}/made"), &layers, (160.0, 120.0));
    let mut nets: BTreeMap<&str, BTreeSet<usize>> = BTreeMap::new();
    let mut pieces: BTreeMap<usize, BTreeSet<&str>> = BTreeMap::new();
    let mut bad = vec![];
    for p in c.pins.iter() {
        match board.piece(0, p.f("x_mm"), p.f("y_mm")) {
            Some(i) => {
                nets.entry(&p["net"]).or_default().insert(i);
                pieces.entry(i).or_default().insert(&p["net"]);
            }
            None => bad.push(format!("no copper at {} pin {}", &p["ref"], &p["pin"])),
        }
    }
    bad.extend(nets.iter().filter(|n| n.1.len() > 1).map(|n| format!("{} in {} pieces", n.0, n.1.len())));
    let met = pieces.values().filter(|n| n.len() > 1);
    bad.extend(met.map(|n| format!("{} meet", n.iter().copied().collect::<Vec<_>>().join(" and "))));
    none(
        "rail_board.copper_files",
        "Nets that are cut or that touch another net in the files for the board maker",
        "faults",
        &bad,
        3,
    )
    .basis(format!(
        "four Gerber files and the holes, drawn in squares of 0.05 mm, against the {} nets of netlist.csv",
        nets.len()
    ))
    .note("Shares nothing with the program that made the files. It does not measure gaps.")
}

fn making(d: &Design, c: &Circuit) -> Vec<Finding> {
    let mut bad = vec![];
    let mut loads = Worst::most();
    let rules = d.rows("../electronics/rules.csv");
    let rule = |n: &str| rules.iter().find(|r| &r["name"] == n).unwrap_or_else(|| panic!("no rule {n}")).f("value");
    let mut kinds: BTreeSet<String> = BTreeSet::new();
    for v in ["M", "MV", "N", "M5"] {
        let mut here: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
        for p in c.pins.iter().filter(|p| &p["kind"] != "test pad" && p["variants"].split(' ').any(|x| x == v)) {
            here.entry(p["kind"].into()).or_default().insert(p["ref"].into());
        }
        for (k, refs) in &here {
            let bought = c.parts.iter().find(|r| &r["group"] == "board" && &r["kind"] == k.as_str());
            let n = bought.map_or(0.0, |r| r.f(&format!("each_{v}")));
            if n != refs.len() as f64 {
                bad.push(format!("{v}: {} {k} in the circuit, {n} bought", refs.len()));
            }
        }
        let placed = table(d, &format!("made/place_{v}"));
        let put: BTreeSet<&str> = placed.iter().map(|p| &p["ref"]).collect();
        let all: BTreeSet<&str> = here.values().flatten().map(|r| r.as_str()).collect();
        bad.extend(all.symmetric_difference(&put).map(|r| format!("{v}: {r} not in both lists")));
        for (m, most_) in [("N08", rule("N08.loads")), ("N21", rule("N21.loads"))] {
            let n = placed.iter().filter(|p| &p["machine"] == m).map(|p| p.f("load")).fold(0.0, f64::max);
            loads.see(n / most_, format!("{v} on {m}: {n} loads"));
        }
        for p in placed.iter() {
            let part = c.parts.iter().find(|r| r["kind"] == p["kind"]);
            let high = part.map_or(99.0, |r| r.f("height_mm"));
            if high <= 0.0 || high > rule(&format!("{}.high", &p["machine"])) {
                bad.push(format!("{v}: {} is {high} mm high for {}", &p["ref"], &p["machine"]));
            }
        }
        kinds.extend(here.into_keys());
    }
    // test pads at their places, and no other pad under the probes
    let mut off = vec![];
    for p in c.pins.iter().filter(|p| &p["kind"] == "test pad") {
        let n = num(p["ref"].trim_start_matches('P'));
        let (x, k) = if n <= 32.0 { (rule("field.x1"), n - 1.0) } else { (rule("field.x2"), n - 33.0) };
        let y = rule("field.y1") + k * rule("field.pitch");
        if (p.f("x_mm") - x).abs() > 0.011 || (p.f("y_mm") - y).abs() > 0.011 {
            off.push(p["ref"].to_string());
        }
    }
    let mut hot = vec![];
    let mut unknown = vec![];
    let mut empty = vec![];
    for r in c.parts.iter().filter(|r| &r["group"] == "board" && kinds.contains(&r["kind"])) {
        match r["oven_C"].trim().parse::<f64>() {
            Ok(t) if t < rule("solder.C") => hot.push(r["kind"].to_string()),
            Ok(_) => {}
            Err(_) => unknown.push(r["value"].to_string()),
        }
        // the same part from a second maker counts if it is no higher and bears the same heat
        let same = |o: &&Row| {
            &o["group"] == "alternative"
                && o["kind"] == r["kind"]
                && o.f("height_mm") <= r.f("height_mm")
                && o["oven_C"] == r["oven_C"]
        };
        let stock = r.f("stock") + c.parts.iter().filter(same).map(|o| o.f("stock")).sum::<f64>();
        if stock < r.f("quantity") {
            empty.push(format!("{} {stock} of {}", &r["maker_number"], &r["quantity"]));
        }
    }
    let made = table(d, "made/checks");
    let wrong: f64 = made.iter().map(|r| r.f("failures")).fold(0.0, f64::max);
    vec![
        none("rail_board.complete", "Differences between circuit, buying list and placing list", "faults", &bad, 3)
            .basis("netlist.csv against parts.csv and place_*.csv for all four variants, heights against rules.csv"),
        most("rail_board.loads", "Changes of reels over what is allowed", loads.value(), "x", 1.0).worst(loads.at).basis("made/place_*.csv against rules.csv"),
        none("rail_board.field", "Test pads that are not where N21 has its probes", "pads", &off, 3).basis("netlist.csv against rules.csv"),
        most("rail_board.layout", "Faults that the program of the tracks still finds in its own work", if made.is_empty() { None } else { Some(wrong) }, "faults", 0.0)
            .basis("made/checks.csv: every net in one piece, gaps, edge")
            .note("Read from the program that also made the files. `copper_files` looks at the nets again by itself, nobody has measured the gaps a second time."),
        none("rail_board.oven", "Kinds of parts that are not made for 260 °C", "kinds", &hot, 5).basis("data sheets, parts.csv"),
        if unknown.is_empty() {
            most("rail_board.oven_unknown", "Kinds of parts whose data sheet gives no figure for the oven", 0.0, "kinds", 0.0).basis("parts.csv")
        } else {
            missing("rail_board.oven_unknown", "Do all other parts survive the oven?", "parts.csv, column oven_C", &format!("The data sheet gives no figure in words for {}.", unknown.join(", ")))
        },
        none("rail_board.stock", "Kinds of parts that the shop had too few of on the day of the price", "kinds", &empty, 5)
            .basis("LCSC, stock for 67 boards. The same part from a second maker is counted too")
            .note("Vacuum sensor: order it from its maker. GZP6859A101KPW50K has the same pins, lands and heat, but there were 9 and it has another scale. XGZP6859A100KPGPN has the same pins and lands, DigiKey had 100, but its maker allows only 230 °C in the oven."),
    ]
}

// --- price ----------------------------------------------------------------------------------------------------------------------

fn price(d: &Design) -> Vec<Finding> {
    let lines = d.rows("data/cost_lines.csv");
    let part = |n: &str, k: f64| {
        lines
            .iter()
            .filter(|r| r["name"].starts_with(n) && r["group"].starts_with("control"))
            .map(|r| r.f("each_USD"))
            .next()
            .map(|p| p * k)
    };
    let count = |m: &str| d.rows("Control/address.csv").iter().filter(|r| &r["module"] == m).count() as f64;
    // without the small things: terminals, joints of the bus and of the feed
    let old: Option<f64> = [
        part("26244", count("DIO8")),
        part("25821", count("AI8")),
        part("26211", count("AO8")),
        lines.iter().find(|r| &r["name"] == "Modbus RTU Relay (D)").map(|r| r.f("each_USD") * count("RL8")),
        lines.iter().find(|r| &r["name"] == "DDR-60G-12").map(|r| r.f("each_USD") * r.f("quantity")),
        lines.iter().find(|r| &r["name"] == "DDR-15G-5").map(|r| r.f("each_USD") * r.f("quantity")),
    ]
    .into_iter()
    .sum();
    let parts = table(d, "parts");
    let new: f64 = parts.iter().map(|r| r.f("quantity") * r.f("unit_USD")).sum();
    let guess: f64 = parts.iter().filter(|r| &r["basis"] == "guess").map(|r| r.f("quantity") * r.f("unit_USD")).sum();
    let named = |n: &str| table(d, "savings").iter().find(|r| &r["name"] == n).map(|r| r.f("value"));
    let off = named("r1.all_first_factory_USD").map(|v| (v - new).abs() / new * 100.0);
    vec![
        most(
            "rail_board.price",
            "Price of R1 for one factory over the six largest things it replaces",
            old.map(|o| new / o),
            "x",
            0.5,
        )
        .worst(format!("{new:.0} USD against {:.0} USD", old.unwrap_or(0.0)))
        .basis("parts.csv added up, with assembly by a board house, against data/cost_lines.csv")
        .note("Without freight, tax and the work of making the cables."),
        most("rail_board.price_sum", "Difference between savings.csv and the sum of parts.csv", off, "%", 0.5)
            .basis("added up again"),
        most("rail_board.price_guess", "Share of that price that is a guess", guess / new * 100.0, "%", 10.0)
            .basis("parts.csv, column basis"),
    ]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let (c, all) = (Circuit::new(d), loads(d));
    let mut out = places(d);
    out.extend(setup(d));
    out.extend(bus(d));
    out.extend(supply(d, &all));
    out.extend(heat(&c, &all));
    out.extend(inputs(&c));
    out.extend(analog(d, &c));
    out.extend(abuse(&c, &all));
    out.push(copper(d, &c));
    out.extend(making(d, &c));
    out.extend(price(d));
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::faults;
    use crate::judge::Status;

    /// Runs where the finished program may not start: shows the results and proves the planted faults of this area.
    /// Results that fail today are named here, so that a new one stands out.
    #[test]
    fn every_fault_of_the_rail_board_is_noticed() {
        let d = Design::here();
        let now = run(&d);
        now.iter().for_each(|f| println!("{}\n         {}", f.line(), f.note));
        let failing: Vec<&str> = now.iter().filter(|f| f.status == Status::Fail).map(|f| f.id.as_str()).collect();
        assert_eq!(failing, KNOWN);
        let mine: Vec<_> = faults::list()
            .into_iter()
            .filter(|f| f.notices.starts_with("rail_board.") && f.notices != "rail_board.room")
            .collect();
        assert!(mine.len() == 41, "{}", mine.len());
        for f in mine {
            assert!(!KNOWN.contains(&f.notices), "{} fails already", f.notices);
            let after = run(&d.with(f.table, f.change.clone()));
            let hit = after.iter().find(|r| r.id == f.notices).expect("a result with that name");
            assert_eq!(hit.status, Status::Fail, "not noticed: {}", f.name);
        }
    }

    const KNOWN: [&str; 1] = ["rail_board.stock"];
}
