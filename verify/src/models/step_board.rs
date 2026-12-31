//! The board D4 on paper: heat, voltages, short circuits, network, parts list and price.
//!
//! Formulas and data sheets only. The moves with the firmware in the loop are in step_drive.rs. Nothing of this board has been built.

use std::collections::{BTreeMap, BTreeSet};
use std::f64::consts::TAU;

use super::gerber;
use super::step_drive::{Axis, axes, guards, henry, setting};
use crate::judge::{Finding, Worst, least, missing, most, none};
use crate::table::Design;

const CYCLE: f64 = 0.004;

const HERE: &str = "../electronics/D4";
const PWM: f64 = 25_000.0;
/// Data sheets of the parts, 24 C unless said: AGM18N10AP, EG2104L, HoYLR1206, LAN9252, LDL1117.
const RDS: f64 = 0.021 * 1.7; // ohm: largest value at 10 V, and hot
const QG: f64 = 12.5e-9;
const QRR: f64 = 87e-9;
const FET_JA: f64 = 65.0; // K/W on 25 x 25 mm copper
const SHUNT: f64 = 0.05;
const DEAD: f64 = 0.8e-6; // longest of the driver
/// A bridge gives at most this part of the supply (core/src/motor.rs: DUTY).
const DUTY: f64 = 0.88;

/// Loss of one motor channel at a steady current across the rotor, W. Bridge, shunts.
fn channel(amps: f64) -> (f64, f64) {
    let on = 2.0 * RDS * amps * amps; // each winding runs through two transistors
    let diode = 0.9 * 1.27 * amps * 4.0 * DEAD * PWM; // both windings: 1.27 I together, two legs with two dead times each
    let edges = 4.0 * QRR * 48.0 * PWM + 48.0 * 1.27 * amps * 2.0 * 20e-9 * PWM;
    let gates = 8.0 * QG * 12.0 * PWM;
    (on + diode + edges + gates, 0.5 * SHUNT * amps * amps)
}

/// What does not depend on the motors, W: (5 V to 3.3 V regulator, everything together).
fn logic() -> (f64, f64) {
    let small = 0.112 + 0.082 + 0.15 + 0.03; // A at 3.3 V: LAN9252 with traffic and its transformers (table 18-5), processor (allowance), receivers and lamps
    let five = small + 4.0 * 0.05; // encoders, 50 mA each, assumed
    let ldo = (5.0 - 3.3) * small;
    let taken = 5.0 * five / 0.8 + 12.6 * 0.03 / 0.8; // both switching regulators at 80 %, assumed
    (ldo, taken - 5.0 * 4.0 * 0.05)
}

/// The board stands in moving air of the cabinet: 160 x 120 mm, both sides, 10 W/m2K.
const BOARD: f64 = 1.0 / (2.0 * 0.16 * 0.12 * 10.0);
const AIR: f64 = 45.0; // more than any cabinet is allowed: the limits in Electrical/Cabinets/heat.csv are 40

fn heat(d: &Design) -> Vec<Finding> {
    let runs: BTreeMap<String, f64> =
        d.rows("data/axes.csv").iter().map(|r| (r["axis"].to_string(), r.f("run_A"))).collect();
    let mut boards: BTreeMap<String, Vec<(String, f64)>> = BTreeMap::new();
    for r in d.rows("Electrical/drives.csv").iter().filter(|r| r["motor"].starts_with("CS-")) {
        let name = r["drive"].split('.').next().unwrap().to_string();
        boards.entry(name).or_default().push((r["axis"].to_string(), *runs.get(&r["axis"]).unwrap_or(&f64::NAN)));
    }
    let (ldo, base) = logic();
    let mut warm = Worst::most();
    let mut all = 0.0;
    for (b, motors) in &boards {
        let p: f64 = base + motors.iter().map(|m| channel(m.1)).map(|c| c.0 + c.1).sum::<f64>();
        all += p;
        warm.see(AIR + p * BOARD, format!("{b}: {p:.1} W"));
    }
    let steady = 4.0; // A: what the firmware allows for ever (core/src/axis.rs: STEADY)
    let (c, s) = channel(steady);
    let full = base + 4.0 * (c + s);
    let hot = AIR + full * BOARD;
    // a motor stands still with all current in one winding: four of the eight transistors get everything
    let stands = |a: f64| (2.0 * RDS * a * a + 0.9 * a * 4.0 * DEAD * PWM + 4.0 * QRR * 48.0 * PWM) / 4.0;
    let one = stands(steady);
    let burst = (guards(d).most as f64 * 1000.0).round() / 1000.0; // A: for one second, the press of N07
    let bears = 1.0 - (hot - 70.0).max(0.0) / 85.0; // W: 1 W up to 70 C, nothing at 155 C, usual for such resistors
    let driver = 2.0 * QG * 12.0 * PWM + 12.0 * 0.5e-3;
    vec![
        most("step_board.board_C", "Warmest board with the motors that hang on it, each with its working current", warm.value(), "C", 85.0)
            .worst(warm.at.clone())
            .basis("losses by formula: 2 Rds I2 with Rds 21 mohm x 1.7, dead time 0.8 us at 0.9 V, Qrr 87 nC x 48 V x 25 kHz, shunts; 10 W/m2K on both sides in air of 45 C")
            .note(format!("all {} boards together {all:.0} W. Efficiency of the regulators assumed: 80 %", boards.len())),
        most("step_board.board_full_C", "Board with 4 A in all four motors for ever, the most that the firmware allows", hot, "C", 95.0)
            .basis("as board_C. Limit: the firmware switches off at 95 C")
            .note(format!("{full:.1} W. The control program sets 5 A for a motor of 57 mm and 5.6 A for the press of N07. The firmware lets {burst} A pass for one second")),
        most("step_board.fet_C", "Hottest transistor of a bridge: motor stands with 4 A in one winding, board at its warmest", hot + one * FET_JA, "C", 150.0)
            .basis("AGM18N10AP: 65 K/W on 25 x 25 mm of copper, at most 150 C")
            .note(format!("{one:.2} W in each of four transistors")),
        most("step_board.burst_fet_C", "The same with the largest current of the firmware, as if it stayed. It lasts one second", hot + stands(burst) * FET_JA, "C", 150.0)
            .basis("as fet_C. The copper needs many seconds to warm up")
            .note(format!("{:.2} W in each of four transistors at {burst} A", stands(burst))),
        most("step_board.burst_shunt", "Loss of a shunt with the largest current of the firmware against what it bears on a hot board", 0.5 * SHUNT * burst * burst / bears, "", 1.0)
            .basis("I2 R x half of the time. HoYLR1206: 1 W at 70 C, less above, nothing at 155 C, usual for its kind"),
        most("step_board.plug_A", "Current in a contact of the motor plug that lasts: 4 A at rest, or the largest current while the motor turns, rms", steady.max(burst / 2f64.sqrt()), "A", 5.0)
            .basis("sockets of 3.0 mm pitch with the terminal 43030: listed with 5 A for each contact. The maker allows up to 8.5 A with thick wire and few contacts"),
        most("step_board.shunt_load", "Loss of a shunt against its rating", 0.5 * SHUNT * steady * steady / 1.0, "of 1 W", 0.5).basis("I2 R x half of the time. HoYLR1206: 1 W at 70 C, derated by half"),
        most("step_board.driver_C", "Gate driver", hot + driver * 160.0, "C", 125.0).basis("2 Qg V f and 0.5 mA at 12 V; SO8 160 K/W, usual value, not in the data sheet"),
        most("step_board.ldo_C", "Regulator for 3.3 V", hot + ldo * 60.0, "C", 125.0)
            .basis("LDL1117: 1.7 V x current. 120 K/W without copper, 60 K/W taken with 3 cm2 of copper on the tab, assumed")
            .note(format!("{ldo:.2} W")),
    ]
}

/// Largest torque at a speed with the supply that is left: the current may lean against the magnets.
fn reach(a: &Axis, rpm: f64, amps: f64, volts: f64) -> f64 {
    let w = rpm * TAU / 60.0;
    let (we, l, k, r) = (50.0 * w, henry(&a.m.kind), a.k(), a.m.ohm);
    let mut best = 0.0f64;
    for n in 0..=60 {
        let id = -amps * n as f64 / 60.0;
        let (mut lo, mut hi) = (0.0, (amps * amps - id * id).max(0.0).sqrt());
        let fits = |iq: f64| (r * id - we * l * iq).hypot(r * iq + we * l * id + k * w) <= volts;
        if !fits(0.0) {
            continue;
        }
        if !fits(hi) {
            for _ in 0..40 {
                let m = 0.5 * (lo + hi);
                if fits(m) { lo = m } else { hi = m }
            }
        } else {
            lo = hi;
        }
        best = best.max(k * lo);
    }
    best
}

fn voltage(all: &[Axis]) -> Vec<Finding> {
    let mut spare = Worst::least();
    let mut by_sheet = Worst::least();
    for a in all.iter().filter(|a| a.work > 0.0) {
        let amps = (setting(&a.m.kind).0 as f64 / 1000.0).min(a.guards.most as f64);
        let volts = DUTY * 48.0 * 0.98 - amps * 2.0 * (0.022 + SHUNT);
        let get = reach(a, a.work_rpm, amps, volts);
        let text = format!("{} {} at {:.0} rpm: {get:.3} Nm for {:.3} Nm", a.m.axis, a.m.kind, a.work_rpm, a.work);
        spare.see(get / a.work, text);
        by_sheet.see(
            a.m.can(a.work_rpm, 48.0 * DUTY) / a.work,
            format!("{} {} at {:.0} rpm", a.m.axis, a.m.kind, a.work_rpm),
        );
    }
    // short stroke: 48 V supply 3 % high, the clamp starts at 52.5 V, the firmware ends it at 60 V, spikes on top
    let spike = 15e-9 * 20.0 / 20e-9; // loop of 15 nH from the capacitor beside the bridge, 20 A in 20 ns
    vec![
        least("step_board.torque_top", "Torque that the board gets out of a motor at the speed of its work over the torque of this work", spare.value(), "x", 1.5)
            .worst(spare.at.clone())
            .basis("dq equations: (R id - we L iq)2 + (R iq + we L id + K w)2 <= (0.88 x 47 V)2. The inductances are assumed"),
        least("step_board.torque_sheet", "The same with the torque curves of the data sheets, stretched to 88 % of the voltage", by_sheet.value(), "x", 1.5)
            .worst(by_sheet.at.clone())
            .basis("physics/motors.csv"),
        most("step_board.bridge_V", "Voltage at a transistor in the worst moment, against 80 % of its rating", 60.0 + spike, "V", 80.0)
            .basis("60 V where the firmware switches off, and L di/dt = 15 nH x 20 A / 20 ns. AGM18N10AP: 100 V, 64 mJ. The 58 V clamp diode lets at most 93.6 V pass (SMBJ58A at 6.4 A)"),
    ]
}

/// A phase is shorted while its transistor is on. Gives the highest current in the transistor and the time until all is off.
///
/// The bridge has 4 uF beside it, inside of the two shunts. So the shunts see the short only when these capacitors are refilled.
fn short(kind: usize, henry: f64, level: f64, delay: f64) -> (f64, f64) {
    let (c, lb, h) = (4e-6, 40e-9, 0.5e-9);
    let (mut vc, mut i, mut supply, mut most, mut t, mut seen) = (48.0f64, 0.0f64, 0.0f64, 0.0f64, 0.0f64, None);
    while t < 20e-6 {
        // supply: current from the 48 V of the board through the upper shunt into the bridge; back: through the lower shunt to 0 V
        let (back, drive, sense) = match kind {
            0 => (supply, vc - (2.0 * RDS + SHUNT) * i, supply.abs()), // phase to phase: in a circle through the capacitors
            1 => (supply - i, vc + SHUNT * (supply - i) - RDS * i, supply.abs()), // phase to 0 V: comes back outside of the lower shunt
            _ => (supply + i, 48.0 - RDS * i - SHUNT * (supply + i) - SHUNT * i, (supply + i).abs()), // phase to 48 V
        };
        supply += h / lb * (48.0 - vc - SHUNT * supply - SHUNT * back);
        let into = if kind == 2 { supply } else { supply - i };
        vc += h / c * into;
        i = (i + h / henry * drive).max(0.0);
        most = most.max(i);
        t += h;
        if seen.is_none() && sense > level / SHUNT {
            seen = Some(t);
        }
        if seen.is_some_and(|s| t > s + delay) {
            return (most, t);
        }
    }
    (most, f64::NAN)
}

fn shorts() -> Vec<Finding> {
    let names = ["phase to phase", "phase to 0 V", "phase to 48 V"];
    // 0.75 V: a slow, cold transistor. 0.5 us: two transistors 0.15, processor 0.05, driver 0.18, gate through 33 ohm 0.08
    let worst = |henry: f64| {
        let mut w = Worst::most();
        for (k, name) in names.iter().enumerate() {
            let (i, t) = short(k, henry, 0.75, 0.5e-6);
            w.see(if t.is_nan() { f64::NAN } else { i }, format!("{name}: {i:.0} A, off after {:.1} us", t * 1e6));
        }
        w
    };
    let (cable, plug) = (worst(1.0e-6), worst(0.08e-6));
    let basis = "circuit with the capacitors beside the bridge, both shunts and the switch-off chain: 0.75 V at 50 mohm, then 0.5 us (sum of the data sheets). Limit: AGM18N10AP, 140 A as a pulse";
    vec![
        most("step_board.short_cable", "Short at the end of 1 m of motor cable or more: highest current in a transistor", cable.value(), "A", 140.0).worst(cable.at.clone()).basis(basis),
        most("step_board.short_plug", "Short right at the plug of the board: highest current in a transistor", plug.value(), "A", 140.0)
            .worst(plug.at.clone())
            .basis(basis)
            .note("80 nH: 70 mm of track to the plug and back. The current of a real transistor also stops growing where it saturates, which is not in the formula"),
    ]
}

fn drivers() -> Vec<Finding> {
    // the capacitor of the upper gate gives its charge in each period and gets it back through 33 ohm and a diode while the lower transistor is on
    let low = (1.0 - DUTY) / 2.0 / PWM - DEAD;
    let charge = QG + 0.1e-3 / PWM; // gate, and 0.1 mA for the driver itself
    let volts = 12.6 * 0.97 - 0.85 - 33.0 * charge / low - 0.5 * charge / 100e-9;
    let start = 5.0 * 33.0 * 4.0 * 100e-9; // four capacitors on one resistor
    // the current is measured at the lower shunt while the lower transistor is on
    let sight = (low - 0.35e-6 - 0.5e-6) * 1e6;
    vec![
        least("step_board.bootstrap", "Voltage for the upper gate at the longest pulse", volts, "V", 9.5)
            .basis("12.6 V - 3 % - diode 0.85 V - 33 ohm x Q / t - Q / 2C. Q = 12.5 nC + 0.1 mA x 40 us. Limit: EG2104L is sure to work above 9.5 V")
            .note("at standstill both legs of a winding switch at half, so the capacitors are filled in each period"),
        most("step_board.bootstrap_start", "Time to charge these capacitors at the start", start * 1e6, "us", 1000.0).basis("5 R C, four capacitors on one 33 ohm. The firmware measures the winding for 2 ms first, with pulses of a quarter"),
        least("step_board.sight", "Time left to measure the current of a winding at the longest pulse", sight, "us", 0.1)
            .basis("lower transistor on for (1 - 0.88) / 2 of 40 us, less 0.8 us dead time, 0.35 us until the amplifier follows (6 MHz, gain 5.1) and 0.5 us for the converter"),
    ]
}

fn line(d: &Design) -> Vec<Finding> {
    let boards: BTreeSet<String> = (d.rows("Electrical/drives.csv").iter())
        .filter(|r| r["motor"].starts_with("CS-"))
        .map(|r| r["drive"].split('.').next().unwrap().to_string())
        .collect();
    let n = boards.len() as f64;
    let bytes = n * (24.0 + 48.0 + 2.0 * 12.0);
    let frames = (bytes / 1450.0).ceil();
    let t = (bytes + frames * 38.0) * 8.0 / 100e6 + n * 1.2e-6 + n * 10.0 * 5e-9 * 2.0;
    // chip select, address, length: 3 bytes for each access. Process data go through a queue of 64 bytes
    let spi = [7.0 * 6.0, 7.0 + 24.0 + 4.0, 7.0 * 6.0, 7.0 + 48.0 + 4.0].iter().sum::<f64>() * 8.0 / 21e6 * 1.5;
    vec![
        most("step_board.frame", "Time on the network for the process data of all boards, share of a cycle", t / CYCLE, "of 4 ms", 0.5)
            .basis("100 Mbit/s: 24 bytes to and 48 bytes from each board, 12 bytes for each order, 1.2 us through each board, 10 m of cable"),
        most("step_board.spi", "Time to move the process data between network chip and processor, share of a cycle", spi / CYCLE, "of 4 ms", 0.1)
            .basis("LAN9252: 7 bytes for each access to a register, queue for the data, 21 MHz, half as much again for the gaps"),
    ]
}

/// The parts list, the drawing and the nets of the board have to tell the same story.
fn paper(d: &Design) -> Vec<Finding> {
    let parts = d.rows(&format!("{HERE}/parts.csv"));
    let place = d.rows(&format!("{HERE}/made/place.csv"));
    let nets = d.rows(&format!("{HERE}/made/netlist.csv"));
    let save = d.rows(&format!("{HERE}/savings.csv"));
    let on_board = |r: &&crate::table::Row| &r["group"] == "board";
    let mut wrong = vec![];
    let mut count: BTreeMap<&str, usize> = BTreeMap::new();
    for p in place.iter() {
        *count.entry(&p["kind"]).or_default() += 1;
    }
    for r in parts.iter().filter(on_board) {
        let have = count.remove(&r["kind"]).unwrap_or(0);
        if have as f64 != r.f("quantity") || r["refs"].split_whitespace().count() != have {
            wrong.push(format!("{}: {} listed, {have} drawn", &r["kind"], &r["quantity"]));
        }
    }
    wrong.extend(count.keys().map(|k| format!("{k} is not in the list")));
    // each part of the list has its pads in the nets, and no net ends at a single pad
    let drawn: BTreeSet<&str> = nets.iter().map(|r| &r["part"]).collect();
    wrong.extend(
        place.iter().filter(|p| !drawn.contains(&p["part"])).map(|p| format!("{} hangs on no net", &p["part"])),
    );
    let mut pads: BTreeMap<&str, usize> = BTreeMap::new();
    for r in nets.iter() {
        *pads.entry(&r["net"]).or_default() += 1;
    }
    let single: Vec<String> = pads.iter().filter(|(_, n)| **n < 2).map(|(k, _)| k.to_string()).collect();
    // heat of the oven
    let unknown: Vec<String> = parts
        .iter()
        .filter(on_board)
        .filter(|r| r["oven_C"].trim().parse::<f64>().is_err())
        .map(|r| r["kind"].to_string())
        .collect();
    let weak: Vec<String> = parts
        .iter()
        .filter(on_board)
        .filter(|r| r.f("oven_C") > 0.0 && r.f("oven_C") < 260.0)
        .map(|r| r["kind"].to_string())
        .collect();
    // prices
    let sum = |g: &[&str]| {
        parts.iter().filter(|r| g.contains(&&r["group"])).map(|r| r.f("quantity") * r.f("unit_USD")).sum::<f64>()
    };
    let named = |n: &str| save.iter().find(|r| &r["name"] == n).map_or(f64::NAN, |r| r.f("value"));
    let here = sum(&["board", "bare"]);
    let there = here + sum(&["assembly"]);
    let bought: f64 = d
        .rows("data/cost_lines.csv")
        .iter()
        .filter(|r| {
            ["CL57E-4A", "16 channel relay board, 24 V", "brake chopper 48 V, 100 W resistor"].contains(&&r["name"])
        })
        .map(|r| r.f("quantity") * r.f("each_USD"))
        .sum();
    let free: Vec<String> = parts.iter().filter(|r| r.f("unit_USD") <= 0.0).map(|r| r["kind"].to_string()).collect();
    vec![
        none("step_board.parts", "Parts list and drawing of the board differ", "lines", &wrong, 6)
            .basis("electronics/D4/parts.csv against made/place.csv and made/netlist.csv"),
        none("step_board.single_pads", "Nets with only one pad", "nets", &single, 6)
            .basis("electronics/D4/made/netlist.csv"),
        most(
            "step_board.price_here",
            "Parts and bare board of one D4 against a bought drive with its share of relay board and brake chopper",
            here,
            "USD",
            bought / 51.0,
        )
        .basis("electronics/D4/parts.csv, prices for 52 boards; data/cost_lines.csv"),
        most(
            "step_board.price_there",
            "One D4 made and assembled by a board house against the same",
            there,
            "USD",
            bought / 51.0,
        )
        .basis("as price_here"),
        most(
            "step_board.savings_right",
            "Error of savings.csv against the sum worked out here",
            (named("board.each_USD") - there)
                .abs()
                .max((named("board.each_here_USD") - here).abs())
                .max((named("bought.replaced_USD") - bought).abs() / 51.0),
            "USD",
            0.05,
        )
        .basis("sum of quantity x price of parts.csv and data/cost_lines.csv"),
        none("step_board.no_price", "Lines of the parts list without a price", "lines", &free, 6)
            .basis("electronics/D4/parts.csv"),
        none("step_board.oven_low", "Parts that do not stand 260 C for 10 s", "kinds", &weak, 6)
            .basis("solder.C in electronics/rules.csv, J-STD-020"),
        if unknown.is_empty() {
            most("step_board.oven_unknown", "Parts whose sheet does not say what heat they stand", 0.0, "kinds", 0.0)
        } else {
            missing(
                "step_board.oven_unknown",
                "Parts whose sheet does not say what heat they stand",
                "data sheets, see parts.csv",
                &format!("{}: {}", unknown.len(), unknown.join(", ")),
            )
        },
        missing(
            "step_board.vendor_id",
            "Vendor ID for the network",
            "ethercat.org: each device needs a vendor ID that only the EtherCAT Technology Group gives out, free for members",
            "the files use 0 and say so",
        ),
        missing(
            "step_board.encoder_type",
            "Do the encoders of 42CME06, 42CME08-BZ and 17HS19-2004-ME1K drive both wires of a pair?",
            "the sheets do not say it",
            "the receivers take single wires too: open inputs rest at half of 3.3 V",
        ),
        missing(
            "step_board.brake_amps",
            "Current of the brakes of 42CME08-BZ",
            "the sheet does not say it",
            "the board gives up to 0.75 A for each brake (fuse that resets itself)",
        ),
    ]
}

/// The files for the board maker, drawn again and compared with the list of nets.
fn files(d: &Design) -> Finding {
    let layers = ["copper_1_top", "copper_2_ground", "copper_3_supply", "copper_4_bottom"];
    let copper = gerber::read(d, &format!("{HERE}/made"), &layers, (160.0, 120.0));
    let pins = d.rows(&format!("{HERE}/made/netlist.csv"));
    let mut nets: BTreeMap<&str, BTreeSet<usize>> = BTreeMap::new();
    let mut pieces: BTreeMap<usize, BTreeSet<&str>> = BTreeMap::new();
    let mut bad = vec![];
    for p in pins.iter() {
        match copper.piece(0, p.f("x_mm"), p.f("y_mm")) {
            Some(i) => {
                nets.entry(&p["net"]).or_default().insert(i);
                pieces.entry(i).or_default().insert(&p["net"]);
            }
            None => bad.push(format!("no copper at {} pin {}", &p["part"], &p["pin"])),
        }
    }
    bad.extend(nets.iter().filter(|n| n.1.len() > 1).map(|n| format!("{} in {} pieces", n.0, n.1.len())));
    bad.extend(pieces.values().filter(|n| n.len() > 1).map(|n| Vec::from_iter(n.iter().copied()).join(" meets ")));
    none(
        "step_board.copper_files",
        "Nets that are cut or that touch another net in the files for the board maker",
        "faults",
        &bad,
        6,
    )
    .basis(format!(
        "four Gerber files and the holes, drawn in squares of 0.05 mm, against the {} nets of netlist.csv",
        nets.len()
    ))
    .note("Shares nothing with the program that made the files. It does not measure gaps")
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = heat(d);
    out.extend(voltage(&axes(d)));
    out.extend(shorts());
    out.extend(drivers());
    out.extend(line(d));
    out.extend(paper(d));
    out.push(files(d));
    out.extend(super::step_stand::run(d));
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::judge::Status;

    #[test]
    fn what_fails_and_what_nobody_knows() {
        let found = run(&Design::here());
        found.iter().for_each(|f| println!("{}  {} | {}", f.line(), f.worst, f.note));
        let not = |s: Status| found.iter().filter(|f| f.status == s).map(|f| f.id.as_str()).collect::<Vec<_>>();
        assert_eq!(not(Status::Fail), ["step_board.torque_sheet", "step_board.short_plug"]);
        assert_eq!(
            not(Status::NoData),
            ["step_board.oven_unknown", "step_board.vendor_id", "step_board.encoder_type", "step_board.brake_amps"]
        );
    }
}
