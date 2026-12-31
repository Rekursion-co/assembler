//! Heat: does the oven get hot enough, do cabinets stay cool, what does a warm day do to long parts?

use std::collections::{BTreeMap, BTreeSet};
use std::f64::consts::PI;

use crate::judge::{Finding, Worst, least, missing, most};
use crate::physics::recipe;
use crate::physics::values::Values;
use crate::table::{Design, found, num, numbers, re};

const OVEN_J_PER_K: f64 = 270.0; // heat capacity of plate, tray and board (study)
const OVEN_LOSS_W_PER_K: f64 = 1.0; // study
const SLOWEST: f64 = 0.5; // K/s, the slowest average heating that the data sheet of the paste allows
const KANTHAL: f64 = 1.45; // Ω·mm²/m, Kanthal A1
const ROOM_C: f64 = 25.0;
const DRIVE_LOSS: f64 = 0.10; // share of motor power lost in step drives, typical
const SUPPLY_LOSS: f64 = 0.08; // NDR-480-48 has 92.5 % efficiency
const TOGETHER: f64 = 0.7; // share of the motors at full load at one moment, assumption of the design
const FAN_M3_H: f64 = 55.0; // our fan M36C behind its mat, two in each cabinet: calculated in design/src/ownduty.py, not measured
const WALLS_W_K: f64 = 10.6; // painted walls of a cabinet of 1200 x 800 x 300, without its back
const ALUMINIUM: f64 = 23.1e-6;
const STEEL: f64 = 12.0e-6;
const WARM: f64 = 10.0; // K between setting up in the morning and a hot afternoon

/// Watts that the design gives the heater of the oven.
fn oven_w(d: &Design) -> Option<f64> {
    d.rows("Electrical/heaters.csv").iter().find(|h| &h["machine"] == "N09").map(|h| h.f("watts"))
}

/// The hottest air that the recipe asks for.
fn hottest(d: &Design) -> Option<f64> {
    let recipe = d.rows("inputs/recipes.csv");
    recipe.iter().filter(|r| &r["machine"] == "N09" && &r["do"] == "heat").map(|r| r.f("value")).reduce(f64::max)
}

/// Power for the slowest heating that the paste allows, at the hottest moment. By hand, beside the simulation.
fn oven_program(d: &Design) -> Finding {
    let q = "Power of the oven heater over the power that the slowest allowed heating needs";
    let need = |to: f64| OVEN_J_PER_K * SLOWEST + OVEN_LOSS_W_PER_K * (to - ROOM_C);
    least("heat.oven_program", q, oven_w(d).zip(hottest(d)).map(|(w, to)| w / need(to)), "x", 1.1)
        .worst("N09")
        .basis("P = C·dT/dt + loss·ΔT, all metal as warm as the air")
        .note("Heat capacity and loss are estimates of the study. The first heating of the real oven gives both. heat.solder_curve plays the whole recipe.")
}

/// The coils are wound here from wire. Their length decides the power.
fn element(d: &Design) -> Finding {
    let buy = d.rows("inputs/buy_as.csv");
    let wire = buy.iter().find(|r| r["match"].contains("Kanthal"));
    let long = wire.and_then(|r| found(r"([\d.]+) m for each coil", &r["specification"]));
    let thick = wire.and_then(|r| found(r"([\d.]+) mm \(20 AWG\)", &r["part_number"]));
    let watts = long.zip(thick).map(|(l, t)| 2.0 * 48.0 * 48.0 / (KANTHAL * num(&l) / (PI / 4.0 * num(&t).powi(2))));
    let off = watts.zip(oven_w(d)).map(|(a, b)| 100.0 * (a / b - 1.0).abs());
    most("heat.element", "Power of the two wound coils of the oven beside the power in the lists", off, "%", 5.0)
        .worst(watts.map_or(String::new(), |w| format!("N09: {w:.0} W")))
        .basis("P = U²/R, R = ρ·L/A, Kanthal A1 1.45 Ω·mm²/m, 48 V, length and diameter of the buying list")
}

/// The recipe is played in the simulated oven: the board lags behind the air, so the air has to be hotter than the paste.
fn solder_curve(d: &Design) -> Finding {
    let q =
        "Figures of the solder curve outside the usual window for SAC305 paste, coldest and hottest place of the board";
    let run = recipe::play(&Values::new(d, "likely"), recipe::Heater::read(d), &recipe::Recipe::read(d));
    let off = run.faults();
    most("heat.solder_curve", q, off.len() as f64, "figures", 0.0)
        .worst(off.join(", "))
        .basis(run.words())
        .note("Simulated with likely values of the oven, physics/parameters.csv. The data sheet of the paste that is bought decides, and trial P02 measures the board.")
}

fn oven_power(d: &Design) -> Finding {
    let reach = oven_w(d).map(|w| ROOM_C + w / OVEN_LOSS_W_PER_K);
    least("heat.oven_reach", "Temperature the oven could reach", reach, "°C", 270.0)
        .worst("N09")
        .basis("steady state P / loss")
}

/// The heat limits have to switch their contactor coils and open above the soldering temperature.
fn cutout(d: &Design) -> Vec<Finding> {
    let heaters = d.rows("Electrical/heaters.csv");
    let mut worst = Worst::least();
    for h in heaters.iter() {
        let two = h["first_opens"] != h["second_opens"] && !h["second_limit"].is_empty();
        worst.see(if two { h.f("contact_A") / h.f("contact_carries_A") } else { 0.0 }, &h["machine"]);
    }
    let oven = heaters.iter().find(|h| &h["machine"] == "N09").map(|h| h.f("limit_C"));
    let above = oven.zip(hottest(d)).map(|(limit, air)| limit - air);
    vec![
        least(
            "heat.cutout_current",
            "Rating of the contact of each heat limit over the current it switches",
            worst.value(),
            "x",
            1.25,
        )
        .worst(worst.at)
        .basis("two limits for each heater, each opens the coil of its own contactor. Zero if one is missing"),
        least(
            "heat.cutout_temperature",
            "Opening temperature of the cut-out above the hottest air of the recipe",
            above,
            "K",
            20.0,
        )
        .worst("N09")
        .basis("must stay closed in a good run, and its thermocouple sits in the air"),
    ]
}

/// Heat of the drives and their 48 V supplies in the two drive cabinets, carried away by two filter fans.
fn cabinets(d: &Design) -> Finding {
    let mut watts: BTreeMap<String, f64> = BTreeMap::new();
    for r in d.rows("Electrical/drives.csv").iter() {
        let c = r["drive"].split('-').next().unwrap();
        *watts.entry(c.into()).or_default() += r.f("watts") * (DRIVE_LOSS + SUPPLY_LOSS) * TOGETHER;
    }
    let mut worst = Worst::most();
    watts.into_iter().for_each(|(c, w)| worst.see(w, c));
    let q = "Warming of the air in the fuller drive cabinet with two fans";
    most("heat.cabinet_rise", q, worst.value().map(|w| w / (2.0 * 0.34 * FAN_M3_H + WALLS_W_K)), "K", 10.0)
        .worst(format!("{}, {:.0} W", worst.at, worst.v))
        .basis("ΔT = P/(0.34·V + 10.6 W/K of the walls), V in m³/h")
        .note("Losses are typical values, the air is calculated. The braking clamps take 40 °C, the room has 30. The fans must keep running when a stop takes 24 V away.")
}

/// Aluminium beds on a steel frame grow by the difference of both materials.
fn growth(d: &Design) -> Finding {
    let mut worst = Worst::most();
    let list = d.rows("data/machines.csv");
    for m in list.iter().map(|r| &r["module"]).collect::<BTreeSet<&str>>() {
        for p in d.rows(&format!("Machines/{m}/parts.csv")).iter() {
            if !p["grade"].contains("AW") || !re("(?i)^(?:bed|base|foot|sole|frame)").is_match(&p["name"]) {
                continue;
            }
            let long = numbers(&p["size"], &['x']).into_iter().fold(0.0, f64::max);
            worst.see(long * (ALUMINIUM - STEEL) * WARM, format!("{m} {} {long:.0} mm", &p["name"]));
        }
    }
    let q = "Growth of the longest aluminium bed against the steel frame, 10 K warmer";
    most("heat.bed_growth", q, worst.value(), "mm", 0.25)
        .worst(worst.at)
        .basis("ΔL = L·(α₁−α₂)·ΔT")
        .note("The limit is half the play of a 5.5 mm hole for M5.")
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = vec![oven_program(d), element(d), solder_curve(d), oven_power(d)];
    out.extend(cutout(d));
    out.extend([
        cabinets(d),
        growth(d),
        missing(
            "heat.small_actuators",
            "Temperature of the 51 small actuators in their guides",
            "trial T7",
            "The maker allows 20 % running time in free air. They sit in aluminium housings here. Measure one.",
        ),
    ]);
    out
}
