//! The motor maker: do the motors that the Assembler winds itself do the work of the bought ones, and can the module
//! in design/Motors make them? The motors come from `magnetics`.

use std::collections::BTreeMap;
use std::f64::consts::PI;

use super::super::magnetics::hybrid::{Hybrid, Shape};
use super::super::magnetics::made::{self, Build, Made, UNLUCKY, USUAL};
use super::super::magnetics::steel;
use crate::judge::{Finding, Worst, least, most, none, round};
use crate::physics::{Case, margin, motors::falling};
use crate::table::{Design, Edit, Row, num, re};

/// Nm of the bought motor's curve that issue B11 asks for: at least 80 %.
const GOAL: f64 = 0.8;

/// The motor of Craiu and Ichim with the lengths that their papers give. What they leave out is estimated: teeth
/// 0.42 of the pitch wide and 0.8 mm deep, ten on a pole, poles 6.5 mm wide, magnets of 1.05 T.
fn published(r: &Row) -> Hybrid {
    let (bore, gap) = (r.f("bore_mm") / 2.0, r.f("gap_mm"));
    let inner = 20.9;
    Hybrid::new(Shape {
        pairs: 90.0,
        steel: &steel::COBALT,
        rotor: (bore - gap) * 1e-3,
        gap: gap * 1e-3,
        tooth_r: 0.42,
        tooth_s: 0.42,
        deep: 0.8e-3,
        per_pole: 10.0,
        cap: 3.8e-3,
        apart: 1.7e-3,
        solid: 1.0,
        magnet: 4.5e-3,
        magnet_out: (inner + r.f("magnet_radial_mm")) * 1e-3,
        magnet_in: inner * 1e-3,
        br: 1.05,
        units: 2.0,
        pole: 6.5e-3,
        neck: 3.3e-3,
        yoke: 2.0e-3,
        yoke_r: 33.5e-3,
        stacking: 0.98,
        shoe: 1.7e-3,
        mouth: 2.4e-3,
        turns: r.f("turns"),
        copper: 0.02e-6,
        turn: 60e-3,
    })
}

fn against_others(d: &Design) -> Vec<Finding> {
    let (mut high, mut off, mut coil, mut others) = (Worst::most(), Worst::most(), Worst::most(), Worst::least());
    for r in d.rows("Motors/proof/published.csv").iter() {
        let h = published(r);
        let name = format!("variant {}", &r["variant"]);
        let torque = 100.0 * (h.holding([r.f("amps"), 0.0]) / r.f("torque_Nm") - 1.0);
        high.see(torque, format!("{name}, {torque:+.0} %"));
        coil.see((100.0 * (h.henry() * 1e3 / r.f("henry_mH") - 1.0)).abs(), &name);
        if &r["variant"] < "3" {
            off.see(torque.abs(), &name);
        } else {
            others.see(torque, &name);
        }
    }
    let magnets = d.rows("Motors/inputs/magnet_motors.csv");
    let mut elmer = Worst::most();
    for e in d.rows("Motors/proof/elmer.csv").iter() {
        let r = magnets.iter().find(|r| r["motor"] == e["motor"]).expect("a motor of elmer.csv");
        let same = Build { trust: 1.0, ..USUAL };
        let s = made::servo_shape(r, same);
        elmer.see((100.0 * (s.per_amp() * e.f("amps_peak") / e.f("torque_Nm") - 1.0)).abs(), &e["motor"]);
    }
    let paper = "3D finite elements of Craiu and Ichim. Their method agreed with the motor that they built and measured, 1.0 Nm at 0.44 A";
    vec![
        most("maker.model_high", "Step motor model above a published motor, torque", high.value(), "%", 5.0)
            .worst(high.at)
            .basis(paper),
        most("maker.model_off", "Step motor model away from two published motors, torque", off.value(), "%", 10.0)
            .worst(off.at)
            .basis(paper)
            .note(format!(
                "The other two come out {} % low. Their poles are not published",
                round(-others.value().unwrap_or(f64::NAN), 0)
            )),
        most("maker.model_coil", "The same for the inductance of the winding, four motors", coil.value(), "%", 10.0)
            .worst(coil.at)
            .basis(paper),
        most(
            "maker.model_elmer",
            "Formulas for the magnet motors away from the fields of Elmer",
            elmer.value(),
            "%",
            6.0,
        )
        .worst(elmer.at)
        .basis("design/Motors/proof/elmer.py, average torque at six positions")
        .note("Two calculations, no measurement. The first motor on the test stand decides"),
    ]
}

fn name(kind: &str) -> &str {
    // letters behind the size name a version with brake, gear, pump or fan, C and D are fans of cabinets, H of an oven
    kind.trim_end_matches(['B', 'G', 'F', 'C', 'D', 'H']).trim_end_matches(['P']).trim_end_matches('A')
}

/// The motor behind a name of replaces.csv: M42B is an M42 with a brake, A15 has an M15.
fn motor<'a>(all: &'a [Made], called: &str) -> &'a Made {
    let exact = all.iter().find(|m| m.name == called);
    let short = match called {
        "A15L" => "M15L",
        c if c.starts_with("A15") => "M15",
        c => name(c),
    };
    exact.or_else(|| all.iter().find(|m| m.name == short)).unwrap_or_else(|| panic!("no motor {called}"))
}

/// A short motor has less skin than the bought one of up to 118 mm. Its flange still leads heat away. A guess.
fn skin(m: &Made) -> f64 {
    (118.0 / (m.length + 20.0)).clamp(1.0, 1.4)
}

pub const TABLE: &str = "Motors/data/made.csv";

/// The lines of physics/motors.csv with the values of the made motors.
fn lines(d: &Design, all: &[Made], build: &str) -> Vec<Row> {
    let list = d.rows("Motors/inputs/replaces.csv");
    let mut out = d.rows("../physics/motors.csv").as_ref().clone();
    for r in out.iter_mut() {
        let kind = r["motor"].to_string();
        let Some(by) = list.iter().find(|l| l["kind"] == kind) else { continue }; // stays bought, `all_replaced` tells
        let m = motor(all, &by["made"]);
        let curve: Vec<String> = m.curve.iter().map(|(n, t)| format!("{n}:{t:.4}")).collect();
        r.set("curve", curve.join(" "));
        r.set("still_Nm", round(m.curve[0].1, 4));
        r.set("amps", round(m.amps, 3));
        r.set("ohm", round(m.ohm, 3));
        r.set("rotor_kgcm2", round(m.inertia, 4));
        r.set("iron_W_krpm", round(m.iron_w, 2));
        // smaller and lighter than the bought motor, so it warms faster and sheds less heat
        r.set("body_J_K", round((m.kg * 1000.0 - m.copper_g) * 0.5, 0));
        r.set("winding_J_K", round(m.copper_g * 0.385 * 1.2, 1));
        r.set("body_K_W", round(r.f("body_K_W") * skin(m), 2));
        r.set("source", format!("{} made here, {build} build", m.name));
    }
    out
}

/// The design with the made motors in the place of the bought ones.
fn with_made(d: &Design, all: &[Made]) -> Design {
    let new = lines(d, all, "");
    d.with("../physics/motors.csv", Edit::Rows(std::sync::Arc::new(move |t| *t = new.clone())))
}

/// The same from the saved table, for the simulated factory. build: usual or unlucky.
pub fn with_table(d: &Design, build: &str) -> Design {
    let end = format!("{build} build");
    let new: Vec<Row> = d.rows(TABLE).iter().filter(|r| r["source"].ends_with(&end)).cloned().collect();
    assert!(!new.is_empty(), "no {build} motors in {TABLE}");
    d.with("../physics/motors.csv", Edit::Rows(std::sync::Arc::new(move |t| *t = new.clone())))
}

fn both(d: &Design) -> (Vec<Made>, Vec<Made>) {
    std::thread::scope(|s| {
        let a = s.spawn(|| made::all(d, USUAL));
        let b = s.spawn(|| made::all(d, UNLUCKY));
        (a.join().unwrap(), b.join().unwrap())
    })
}

/// Text of the table that `verify motors` writes.
fn table(d: &Design, usual: &[Made], unlucky: &[Made]) -> String {
    let head = "motor,kind,still_Nm,amps,ohm,rotor_kgcm2,curve,iron_W_krpm,brake_Nm,body_J_K,body_K_W,winding_J_K,winding_K_W,limit_C,source";
    let mut out = format!("{head}\n");
    for (all, build) in [(usual, "usual"), (unlucky, "unlucky")] {
        for r in lines(d, all, build) {
            let cells: Vec<String> = head.split(',').map(|c| r[c].replace(',', ";")).collect();
            out += &format!("{}\n", cells.join(","));
        }
    }
    out
}

pub fn write(d: &Design) -> bool {
    let (usual, unlucky) = both(d);
    for (all, build) in [(&usual, "usual"), (&unlucky, "unlucky")] {
        println!("\n{build} build");
        for m in all.iter() {
            let curve: Vec<String> = m.curve.iter().map(|p| format!("{:.0}:{:.3}", p.0, p.1)).collect();
            println!(
                "{:5} hold {:.3} Nm, detent {:.3}, {:.2} A, {:.2} Ohm, {:.2} mH, {:.4} kgcm2, slot {:.2}, {:.1} mm, {:.2} kg, copper {:.0} g, {} sheets | {}",
                m.name,
                m.hold,
                m.detent,
                m.amps,
                m.ohm,
                m.henry * 1e3,
                m.inertia,
                m.fill,
                m.length,
                m.kg,
                m.copper_g,
                m.sheets,
                curve.join(" ")
            );
        }
    }
    let path = d.path(TABLE);
    std::fs::create_dir_all(path.parent().unwrap()).expect("folder of the table");
    std::fs::write(&path, table(d, &usual, &unlucky)).expect("the table can be written");
    let mut sizes =
        String::from("motor,sheets,length_mm,half_mm,kg,copper_g,ohm,mH,hold_Nm,rotor_kgcm2,amps_rms,curve_unlucky\n");
    for (m, bad) in usual.iter().zip(&unlucky) {
        let curve: Vec<String> = bad.curve.iter().map(|(n, t)| format!("{n}:{t:.4}")).collect();
        sizes += &format!(
            "{},{},{:.1},{},{:.3},{:.1},{:.3},{:.3},{:.4},{:.4},{:.2},{}\n",
            m.name,
            m.sheets,
            m.length,
            m.half,
            m.kg,
            m.copper_g,
            m.ohm,
            m.henry * 1e3,
            m.hold,
            m.inertia,
            m.amps,
            curve.join(" ")
        );
    }
    std::fs::write(d.path("Motors/data/motors.csv"), sizes).expect("the table can be written");
    true
}

fn against_bought(d: &Design, usual: &[Made], unlucky: &[Made]) -> Vec<Finding> {
    let kinds = d.rows("../physics/motors.csv");
    let points = |r: &Row| -> Vec<(f64, f64)> {
        r["curve"].split_whitespace().filter_map(|q| q.split_once(':').map(|(a, b)| (num(a), num(b)))).collect()
    };
    let (mut good, mut bad) = (Worst::least(), Worst::least());
    for r in d.rows("Motors/inputs/replaces.csv").iter() {
        let Some(k) = kinds.iter().find(|k| k["motor"] == r["kind"]) else { continue };
        if &k["kind"] == "servo" {
            continue; // these are sized for their axes, see maker.torque_sure
        }
        for (rpm, want) in points(k) {
            for (all, worst) in [(usual, &mut good), (unlucky, &mut bad)] {
                let m = motor(all, &r["made"]);
                worst.see(falling(rpm, &m.curve) / want, format!("{} for {} at {rpm} rpm", m.name, &r["bought"]));
            }
        }
    }
    let basis = "curves of physics/motors.csv, same current rules and 48 V";
    let made = with_made(d, unlucky);
    let all = margin::all(&Case::new(&made, "likely", &[]));
    let weak = &all[0];
    let below: Vec<String> =
        all.iter().filter(|m| m.low < 1.0).map(|m| format!("{} {}", m.axis, round(m.low, 2))).collect();
    vec![
        least(
            "maker.curve_usual",
            "Torque of a usual made motor over the bought step motor, worst speed",
            good.value(),
            "x",
            GOAL,
        )
        .worst(good.at)
        .basis(basis)
        .note("80 % is the goal of issue B11"),
        least("maker.curve_unlucky", "The same for an unlucky motor", bad.value(), "x", 0.7)
            .worst(bad.at)
            .basis("gap 0.015 mm wider, magnet 5 % weaker, iron loss 1.6 times, model 10 % too good"),
        least(
            "maker.torque_sure",
            "Torque of unlucky made motors over the hardest move, one draw in twenty is worse",
            weak.low,
            "x",
            1.0,
        )
        .worst(if below.is_empty() { weak.axis.clone() } else { below.join(", ") })
        .basis(format!("as physics.torque_sure, with the made motors in all {} axes", all.len())),
    ]
}

/// Does the winding go into the slot, does the motor fit its place, does it stay cool, does the magnet survive?
fn bodies(d: &Design, usual: &[Made]) -> Vec<Finding> {
    let kinds = d.rows("../physics/motors.csv");
    let (mut fill, mut bare, mut heat, mut weak, mut iron) =
        (Worst::most(), Worst::most(), Worst::most(), Worst::least(), Worst::most());
    for m in usual {
        fill.see(m.fill, &m.name);
        bare.see(m.bare, &m.name);
        iron.see(m.teeth_t.max(m.yoke_t), &m.name);
        if m.servo {
            weak.see(m.weakest, &m.name);
        }
    }
    let axes = d.rows("data/axes.csv");
    for r in d.rows("Motors/inputs/replaces.csv").iter() {
        let Some(k) = kinds.iter().find(|k| k["motor"] == r["kind"]) else { continue };
        let m = motor(usual, &r["made"]);
        // a servo carries its hardest steady load for good, a step motor stands with 70 % of its current
        let need = axes.iter().filter(|a| a["motor"] == r["kind"]).map(|a| a.f("torque_Nm")).fold(0.0, f64::max);
        let (amps, phases) = if m.servo { (need / m.nm_per_amp, 3.0) } else { (0.7 * m.amps, 2.0) };
        // the 400 W class has the lift of N01. It works upwards only, so at most half of the time
        let lifts = axes.iter().any(|a| a["motor"] == r["kind"] && &a["dir"] == "z" && a.f("torque_Nm") >= need);
        let share = if m.servo && lifts { 0.5 } else { 1.0 };
        let iron = if m.servo { m.iron_w * 3f64.powf(1.5) } else { 0.0 };
        let body = k.f("body_K_W") * skin(m);
        let mut t = 80.0;
        for _ in 0..40 {
            let copper = share * phases * amps * amps * m.ohm * (1.0 + 0.00393 * (t - 20.0));
            t = 40.0 + copper * (body + k.f("winding_K_W")) + iron * body;
        }
        heat.see(t, format!("{} for {}", m.name, &r["bought"]));
    }
    vec![
        most("maker.slot_fill", "Wire with varnish in the free space of a slot", fill.value(), "", 0.62)
            .worst(fill.at)
            .basis("round wire from a needle fills 0.60 to 0.65 of the space that the needle leaves free (assumption)"),
        most("maker.copper_fill", "Copper in the whole slot, with needle lane and insulation", bare.value(), "", 0.35)
            .worst(bare.at)
            .basis("needle winding generally reaches 30 to 35 %, US patent 11171529"),
        most("maker.winding_heat", "Winding for good in air of 40 °C: step motors standing at 70 % current, servos at their hardest load, a lift half of the time", heat.value(), "°C", 130.0)
            .worst(heat.at)
            .basis("copper and iron loss through the thermal resistances of physics/motors.csv")
            .note("The wire and the epoxy bear 155 °C"),
        least("maker.magnet_safe", "Flux density left in a block at one and a half times the highest current", weak.value(), "T", 0.3)
            .worst(weak.at)
            .basis("grade N42SH keeps its strength down to 0.2 T at 100 °C"),
        most("maker.steel_full", "Highest flux density in teeth and yoke", iron.value(), "T", 1.75)
            .worst(iron.at)
            .basis("M270-35A carries 1.70 T at 10,000 A/m, EN 10106"),
    ]
}

/// Every motor on the buying list needs a made one.
fn all_replaced(d: &Design) -> Vec<Finding> {
    let mut have: Vec<(String, f64)> = vec![];
    for r in d.rows("Motors/inputs/replaces.csv").iter() {
        match have.iter_mut().find(|h| h.0 == r["kind"]) {
            Some(h) => h.1 += r.f("pieces"),
            None => have.push((r["kind"].into(), r.f("pieces"))),
        }
    }
    // these motors stay bought, each kind for a reason that somebody has written down
    let stay = d.rows("Motors/inputs/still_bought.csv");
    let mut stays: Vec<(String, f64)> = (stay.iter())
        .filter(|r| !r["reason"].trim().is_empty())
        .map(|r| (r["bought"].to_string(), r.f("pieces")))
        .collect();
    let kept: f64 = stays.iter().map(|s| s.1).sum();
    let mut want: Vec<(String, f64)> = vec![];
    for r in d.rows("data/motor_space.csv").iter() {
        let m = &r["motor"];
        if let Some(s) = stays.iter_mut().find(|s| s.0 == m && s.1 > 0.0) {
            s.1 -= 1.0;
            continue;
        }
        let kind = if m.starts_with("Actuonix") { "L12" } else { m };
        match want.iter_mut().find(|h| h.0 == kind) {
            Some(h) => h.1 += 1.0,
            None => want.push((kind.into(), 1.0)),
        }
    }
    let place = |k: &str| match k {
        "24 V worm gearmotor" => "gear motor 24 V".to_string(),
        "230 V oven fan" => "oven fan".into(),
        "inside the purchased unit" => "gear motor 12 mm".into(),
        k => k.into(),
    };
    let bad: Vec<String> = (want.iter())
        .filter(|(k, n)| have.iter().find(|h| h.0 == place(k)).is_none_or(|h| h.1 < *n))
        .map(|(k, n)| format!("{k}: {n}"))
        .collect();
    let mut bad = bad;
    bad.extend(
        stays.iter().filter(|s| s.1 > 0.0).map(|s| format!("{} more {} stay bought than there are places", s.1, s.0)),
    );
    let mut all: f64 = want.iter().map(|w| w.1).sum::<f64>() + kept;
    // the hand stations have buying lists of their own
    let list = d.rows("Motors/inputs/replaces.csv");
    for station in ["Bench", "Winding"] {
        for r in d.rows(&format!("Stations/{station}/purchased.csv")).iter() {
            let part = &r["part"];
            if ["step motor", "servo", "gear motor", "gearmotor", "actuator", "pump"].iter().any(|w| part.contains(w)) {
                let made: f64 = list.iter().filter(|l| part.contains(&l["bought"])).map(|l| l.f("pieces")).sum();
                all += r.f("quantity");
                if made < r.f("quantity") {
                    bad.push(format!("{station}: {part}"));
                }
            }
        }
    }
    // the cells and the extractors have motors too
    for (folder, kind, times) in [
        ("Mill", "mill cell", 1.0),
        ("Lathe", "lathe cell", 1.0),
        ("Gauge", "gauge cell", 1.0),
        ("Lift", "tray lift", 1.0),
        ("Axis", "axis cell", 1.0),
        ("Motors", "motor cell", 1.0),
        ("Extractor", "shop", 2.0),
    ] {
        let mut motors: BTreeMap<String, f64> = BTreeMap::new();
        for r in d.rows(&format!("{folder}/data/parts.csv")).iter() {
            if &r["make"] == "buy" && re(r"^(M\d\d[A-Z]?|A15L?)$").is_match(&r["material"]) {
                *motors.entry(r["material"].into()).or_default() += times;
            }
        }
        for (motor, n) in motors {
            let made: f64 = (list.iter())
                .filter(|l| {
                    &l["kind"] == kind && l["made"].starts_with(&motor) && (l["made"] == motor || motor == "M36")
                })
                .map(|l| l.f("pieces"))
                .sum();
            all += n;
            if made < n {
                bad.push(format!("{kind}: {n} {motor}"));
            }
        }
    }
    vec![
        none("maker.none_bought", "Motors of axes, hand stations, cells and extractors without a made one in replaces.csv", "kinds", &bad, 5)
            .basis(format!("{all} places of data/motor_space.csv, Stations/*/purchased.csv and the parts of the motor cell, mill cell, lathe cell, gauge cell, axis cell, tray lift and extractors. {kept} of them stay bought, Motors/inputs/still_bought.csv says why"))
            .note("Motors inside bought appliances: fast.none_hidden"),
    ]
}

/// The small motors of the winding station: loads and room of inputs/stations.csv.
fn stations(d: &Design, unlucky: &[Made]) -> Vec<Finding> {
    let (mut strong, mut room) = (Worst::least(), Worst::least());
    let list = d.rows("Motors/inputs/replaces.csv");
    let front = d.rows("Motors/made/front.csv"); // as they are drawn, with the encoder board behind them
    for r in d.rows("Motors/inputs/stations.csv").iter() {
        let Some(by) = list.iter().find(|l| l["kind"] == r["kind"]) else { continue }; // `all_replaced` tells
        let m = motor(unlucky, &by["made"]);
        let need = r.f("load_N") * (r.f("arm_mm") + r.f("lead_mm") / (2.0 * PI * r.f("eff"))) / 1000.0;
        strong.see(m.curve[0].1 / need, format!("{} as {}", m.name, &r["kind"]));
        let drawn = front.iter().find(|q| q["motor"] == by["made"] && by["made"].starts_with('M'));
        let long = drawn.map_or(m.length, |q| q.f("long"));
        room.see(r.f("room_mm") - long - r.f("extra_mm"), format!("{} as {}", m.name, &r["kind"]));
    }
    vec![
        least(
            "maker.station_torque",
            "Torque of unlucky made motors in the winding station over the need",
            strong.value(),
            "x",
            1.3,
        )
        .worst(strong.at)
        .basis("wire tension at the end of the range of the load cell. The station turns with 5 rpm"),
        least("maker.station_room", "Length left for the made motors in the winding station", room.value(), "mm", 1.0)
            .worst(room.at)
            .basis("inputs/stations.csv, sizes from Stations/Winding/purchased.csv, the motors as they are drawn in Motors/made/front.csv"),
    ]
}

/// Forces of the small actuators: motor M15 straight on a screw M2 x 0.4, with the current that the program of their board gives it.
fn actuators(d: &Design, usual: &[Made]) -> Vec<Finding> {
    const FRICTION: f64 = 0.20; // bronze nut with a poor grease. 0.15 is usual
    const REST: f64 = 1.5e-3; // Nm that bearings and wiper take, as in electronics/drive/sim.py
    const MAGNET: f64 = 0.95; // magnets 5 % weaker than drawn
    let (lead, radius) = (0.4e-3, 0.87e-3);
    let set = d.rows("../electronics/drive/settings.csv");
    let amps_rms =
        |name: &str| set.iter().find(|r| &r["name"] == name).map_or(0.0, |r| r.f("i_max_mA")) / 1000.0 / 2f64.sqrt();
    let rise = lead / (2.0 * PI * radius);
    let rub = FRICTION / (30f64.to_radians()).cos();
    let arm = radius * (rise + rub) / (1.0 - rise * rub);
    let collar = 0.0015 * 1.8e-3; // a ball bearing takes the thrust
    let per_nm = 1.0 / (arm + collar);
    let (mut force, mut heat) = (Worst::least(), Worst::most());
    for r in d.rows("data/axes.csv").iter().filter(|r| r["motor"].contains("Actuonix")) {
        let two = if r["note"].contains("two") || r["note"].contains("ganged") { 2.0 } else { 1.0 };
        let hangs = if &r["dir"] == "z" { r.f("moved_kg") * 9.81 } else { r.f("moved_kg") * 9.81 * 0.3 };
        // the head of N17 hangs on moving rollers, which halve its weight for the actuators
        let help = if r["note"].contains("2 to 1") { 2.0 } else { 1.0 };
        let feed = if r["note"].contains("90 N is needed") { 90.0 } else { r.f("force_N") };
        let need = (hangs / help + feed) / two + 2.0;
        // the strong version has 10 mm of stroke
        let m = motor(usual, if feed / two > 25.0 && r.f("stroke") <= 10.0 { "A15L" } else { "A15" });
        let can = (amps_rms(if m.name.ends_with('L') { "a15l" } else { "a15" }) * m.nm_per_amp * MAGNET - REST)
            .max(0.0)
            * per_nm;
        force.see(can / need, format!("{} needs {need:.0} N, it gives {can:.0} N", &r["axis"]));
        // one stroke at 8 mm/s with the current that this force needs, out and home every minute
        let amps = need / per_nm / m.nm_per_amp;
        let watt = 3.0 * amps * amps * m.ohm * 1.3;
        let share = (2.0 * r.f("stroke").max(3.0) / 8.0 / 60.0).min(1.0);
        heat.see(40.0 + watt * share * 22.0, &r["axis"]);
    }
    vec![
        least(
            "maker.actuator_force",
            "Force of the made actuator over the need, with a poor grease",
            force.value(),
            "x",
            1.15,
        )
        .worst(force.at)
        .basis("screw M2 x 0.4, friction 0.20, i_max_mA of electronics/drive/settings.csv, data/axes.csv. 2 N come on top of each need. The simulation of the boards has the losses of the motor too"),
        most(
            "maker.actuator_heat",
            "Winding of an actuator that goes out and home every minute",
            heat.value(),
            "°C",
            110.0,
        )
        .worst(heat.at)
        .basis("copper loss through 22 K/W, a guess for a body of 15 x 18 x 82 mm"),
        least("maker.actuator_holds", "Friction of the screw over what would let it turn back", rub / rise, "x", 1.5)
            .basis("a screw holds by itself if its friction is larger than its slope"),
    ]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let (usual, unlucky) = both(d);
    let (mut out, bought) = std::thread::scope(|s| {
        let a = s.spawn(|| against_others(d));
        let b = s.spawn(|| against_bought(d, &usual, &unlucky));
        (a.join().unwrap(), b.join().unwrap())
    });
    out.extend(bought);
    out.extend(bodies(d, &usual));
    out.extend(all_replaced(d));
    out.extend(stations(d, &unlucky));
    out.extend(actuators(d, &usual));
    let old = !d.exists(TABLE) || d.text(TABLE).replace('\r', "") != table(d, &usual, &unlucky);
    out.push(
        most(
            "maker.table_old",
            "Saved motor table that differs from a fresh calculation",
            old as u8 as f64,
            "tables",
            0.0,
        )
        .basis("design/Motors/data/made.csv. cargo run --release -- motors writes it"),
    );
    out
}
