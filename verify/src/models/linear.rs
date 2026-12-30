//! Our own linear unit and ground screws, design/Linear: bodies, load and life of the wheels, preload, nut, torque, critical speed.
//!
//! The same rules as in design/Linear/src/choose.py, worked out again from the loads of the axes. Life has a second way: the
//! rule that the maker of the DualVee wheels gives for a wheel of the same size.

use std::collections::BTreeMap;
use std::f64::consts::PI;

use super::motorcell::{Cell, shapes, tell};
use super::turning::{p as process, size};
use crate::judge::{Finding, Worst, least, most, none, round};
use crate::physics::values::Dice;
use crate::table::{Design, Row, num};

pub fn run(d: &Design) -> Vec<Finding> {
    look_at(d, 4)
}

/// Every fault on a line of its own.
pub fn every(d: &Design) -> bool {
    tell(&look_at(d, usize::MAX))
}

fn look_at(d: &Design, limit: usize) -> Vec<Finding> {
    let mut out = shapes(&Cell::of(d, "Linear"), d, "linear", "linear unit", false, limit).0;
    out.extend(axes(d, limit));
    out.extend(bought_screws(d));
    if ["preload", "preload_high", "springs"].iter().any(|n| d.wants(&format!("linear.{n}"))) {
        out.extend(preload(d));
    }
    out.retain(|f| d.wants(&f.id));
    out
}

fn of(d: &Design, name: &str) -> f64 {
    d.rows("Linear/inputs/unit.csv").iter().find(|r| &r["name"] == name).map_or(f64::NAN, |r| r.f("value"))
}

fn or0(r: &Row, name: &str) -> f64 {
    let v = r.f(name);
    if v.is_finite() { v } else { 0.0 }
}

/// Newton on the wheels of a carriage: away from the base on the worst one, and sideways on it.
struct Wheels {
    lift: f64,
    side: f64,
    turn: f64, // of the side load, what comes from outside
}

fn wheels(d: &Design, m: &Row, up: bool, preload: f64) -> Wheels {
    let weight = if up { 0.0 } else { or0(m, "load_kg") * 9.81 };
    let (x, y) = (of(d, "wheel_x") / 1000.0, of(d, "wheel_y") / 1000.0);
    // four wheels, two on each side of the middle: a moment pushes two of them and frees the others
    let lift = weight / 4.0 + or0(m, "pitch_Nm") / (4.0 * x) + or0(m, "roll_Nm") / (4.0 * y);
    // a turn in the plane of the base: one wheel of a pair may have to carry it alone
    let turn = or0(m, "yaw_Nm") / (2.0 * x);
    let side = preload + turn;
    // a V of 90 degrees pushes a wheel away sideways as hard as it is lifted
    Wheels { lift, side: side.max(lift), turn }
}

/// Pressure of a flank on its way, N/mm2: two steel bodies, a round one of the radius of the flank on a flat one, along a line.
fn pressure(d: &Design, w: &Wheels) -> f64 {
    let n = (w.lift + w.side) * 0.5f64.sqrt();
    let e = 2.1e5 / (1.0 - 0.09);
    (n * e / (2.0 * PI * of(d, "flank_mm") * of(d, "contact_r") * 2f64.sqrt())).sqrt()
}

/// Life in km: first by the bearings in the wheel, then by the rule for DualVee wheels.
fn life(d: &Design, w: &Wheels) -> (f64, f64) {
    let r = of(d, "contact_r");
    // the lift acts at the edge of the wheel and tilts it on its two bearings
    let radial = w.side / 2.0 + w.lift * r / of(d, "bearing_apart");
    let load = radial.max(0.56 * radial + 1.6 * w.lift);
    let bearings = (of(d, "bearing_C") / load).powi(3) * 2.0 * PI * r;
    let share = w.lift / of(d, "dualvee_axial_N") + w.side / of(d, "dualvee_radial_N");
    (bearings, of(d, "dualvee_km") / share.powi(3))
}

/// mm that each axis runs in one round of its machine, and the seconds of the round.
fn travel(d: &Design) -> BTreeMap<String, (f64, f64)> {
    let mut out = BTreeMap::new();
    let mut names: Vec<String> = d.rows("data/stages.csv").iter().map(|r| r["machine"].to_string()).collect();
    names.sort();
    names.dedup();
    for m in names {
        let Some(rows) = d.rows_if(&format!("Machines/{m}/moves.csv")) else { continue };
        let mut steps: BTreeMap<String, f64> = BTreeMap::new();
        let mut ways: BTreeMap<String, f64> = BTreeMap::new();
        for r in rows.iter().filter(|r| &r["sequence"] == "nominal") {
            let s = steps.entry(r["step"].to_string()).or_default();
            *s = s.max(or0(r, "seconds"));
            *ways.entry(r["axis"].to_string()).or_default() += (or0(r, "target") - or0(r, "start")).abs();
        }
        let whole: f64 = steps.values().sum();
        out.extend(ways.into_iter().map(|(a, w)| (a, (w, whole))));
    }
    out
}

fn gives(d: &Design, motor: &str, rpm: f64) -> f64 {
    let own = d.rows("Motors/data/motors.csv");
    let name = if motor == "CS-57" { "M57" } else { "M42" };
    let v: Vec<(f64, f64)> = own.iter().find(|r| &r["motor"] == name).map_or(vec![], |r| {
        r["curve_unlucky"].split_whitespace().filter_map(|q| q.split_once(':')).map(|(a, b)| (num(a), num(b))).collect()
    });
    v.windows(2)
        .find(|w| rpm <= w[1].0)
        .map_or(v.last().map_or(f64::NAN, |q| q.1), |w| w[0].1 + (w[1].1 - w[0].1) * (rpm - w[0].0) / (w[1].0 - w[0].0))
}

fn axes(d: &Design, limit: usize) -> Vec<Finding> {
    let u = |n: &str| of(d, n);
    let choice = d.rows("Linear/data/choice.csv");
    let (all, moments, stages) = (d.rows("data/axes.csv"), d.rows("Stages/moments.csv"), d.rows("data/stages.csv"));
    let run = travel(d);
    let (mut press, mut km, mut km2) = (Worst::most(), Worst::least(), Worst::least());
    let (mut torque, mut nut, mut hours, mut whip) = (Worst::least(), Worst::most(), Worst::least(), Worst::most());
    let (mut give, mut stud) = (Worst::most(), Worst::most());
    let k = springs(d);
    let mut wrong = vec![];
    let mut own = [0usize; 2];
    for r in choice.iter() {
        let name = format!("{} {}", &r["axis"], &r["item"]);
        let same = |q: &&Row| q["axis"] == r["axis"] && q["item"] == r["item"];
        let (Some(m), Some(s)) = (moments.iter().find(same), stages.iter().find(same)) else {
            wrong.push(format!("{name} is not an axis"));
            continue;
        };
        let a = all.iter().find(|a| a["axis"] == r["axis"]).expect("an axis");
        let unit = s["unit"].starts_with("KK60");
        let up = &a["dir"] == "z";
        let (dia, lead, starts) = size(&r["size"]);
        if lead != s.f("lead") || (unit && r.f("rail_mm") != s.f("rail_mm")) {
            wrong.push(format!("{name} has another size than its axis"));
        }
        let kg = or0(m, "load_kg");
        let mut fine = true;
        let mut rub = 0.01 * kg * 9.81 + 3.0;
        let is = &r["own"] == "yes";
        if unit {
            // a warm day: the carriage of aluminium grows more than the base and presses the wheels harder
            let w = wheels(d, m, up, u("preload_N") * u("preload_more"));
            let (q, (l, l2)) = (pressure(d, &w), life(d, &w));
            let moves = (sideways(&w, &k, u("preload_N")) + (w.lift - u("preload_N")).max(0.0) / k.soft) / 1000.0;
            fine &= q <= u("rolling_MPa") && l.min(l2) >= u("min_km") && moves <= u("give_mm");
            rub = 4.0 * (u("roll_mu") * w.side * 2.0 + u("wiper_N"));
            if is {
                press.see(round(q, 0), &name);
                km.see(round(l, 0), &name);
                km2.see(round(l2, 0), &name);
                give.see(round(moves, 3), &name);
                let all = (w.turn + 0.2 * w.side).max(w.lift).max(u("preload_N") * u("preload_more"));
                stud.see(round(all * 17.7 / (PI * 125.0 / 32.0), 0), &name);
            }
        }
        let share = if a["note"].contains("ganged") { or0(a, "motors").max(1.0) } else { 1.0 };
        let steady = if up { kg * 9.81 / share } else { 0.0 } + rub;
        let work = or0(a, "force_N") / share;
        let top = steady + work + kg / share * u("accel");
        // thread: the load climbs a slope, the flank leans by 15 degrees
        let deep = u("thread_deep");
        let mid = dia - deep;
        let (rise, flank) = (lead / PI / mid, u("thread_flank").to_radians().cos());
        let mu = u("nut_mu") / flank;
        let need = top * mid / 2000.0 * (rise + mu) / (1.0 - mu * rise);
        let rpm = or0(s, "rpm");
        let has = gives(d, &s["motor"], rpm) / need;
        let long = u(if unit { "nut_mm" } else { "loose_nut_mm" });
        let area = PI * mid * deep * long / (lead / starts) / 2.0;
        let (way, round_) = run.get(&r["axis"]).copied().unwrap_or((0.0, 1.0));
        // m that the flanks rub in an hour of work without a pause
        let slide = way / round_ * 3.6 * (1.0 + 1.0 / rise / rise).sqrt();
        let wear = u("nut_wear") * (steady + work / 2.0) * slide / area;
        let life_ = if wear > 0.0 { (u("nut_backlash") / wear).min(99_999.0) } else { 99_999.0 };
        let free = if or0(s, "rail_mm") > 0.0 { or0(s, "rail_mm") } else { 300.0 };
        // first bending of a shaft that is held at one end and led at the other
        let core = (dia - 2.0 * deep) / 1000.0;
        let critical =
            60.0 / 2.0 / PI * 3.927f64.powi(2) / (free / 1000.0).powi(2) * (2.1e11 / 7850.0f64).sqrt() * core / 4.0;
        fine &= has >= 1.5 && top / area <= u("nut_MPa") && life_ >= u("min_hours") && rpm / critical <= 0.8;
        if is {
            own[unit as usize] += 1;
            torque.see(round(has, 2), &name);
            nut.see(round(top / area, 2), &name);
            hours.see(round(life_, 0), &name);
            whip.see(round(rpm / critical, 2), &name);
        }
        if fine != is {
            wrong.push(format!("{name}: {} here, {} in the table", if fine { "fit" } else { "not fit" }, &r["own"]));
        }
    }
    let units = stages.iter().filter(|s| s["unit"].starts_with("KK60")).count();
    let listed = choice.iter().filter(|r| &r["kind"] == "unit").count();
    if units != listed {
        wrong.push(format!("{units} units in the machines, {listed} in the table"));
    }
    vec![
        none("linear.choice", "Axes for which this model chooses otherwise than the table", "axes", &wrong, limit)
            .basis("Linear/data/choice.csv against loads, speeds and motors of all axes")
            .note(format!("{} units and {} screws are our own", own[1], own[0])),
        most("linear.pressure", "Pressure of a wheel on its way", press.value(), "N/mm2", u("rolling_MPa"))
            .worst(press.at)
            .basis("Hertz, line contact of steel on steel. Limit: rolling without end for plain steel of 200 HB, ISO 6336-5"),
        least("linear.wheels", "Life of the wheels by their bearings", km.value(), "km", u("min_km")).worst(km.at).basis("MR106, 715 N, one of ten fails"),
        least("linear.wheels_dualvee", "Life of the wheels by the rule of a maker of such wheels", km2.value(), "km", u("min_km"))
            .worst(km2.at)
            .basis("DualVee W1: load share to the third power, 55.6 km at full load, with oil on the way"),
        most("linear.give", "Way that a carriage moves at a wheel under its load", give.value(), "mm", u("give_mm"))
            .worst(give.at)
            .basis("a pair of wheels as two springs with preload. When one lets go, the soft stud holds alone"),
        most("linear.stud", "Bending of the neck of a stud", stud.value(), "N/mm2", 300.0)
            .worst(stud.at)
            .basis("neck of 5 mm, 17.7 mm from the middle of the wheel. C45, hardened and tempered, yields at 430"),
        least("linear.torque", "Torque of an unlucky own motor over the need of its axis", torque.value(), "x", 1.5)
            .worst(torque.at)
            .basis("friction 0.12 in the nut, load, work and start of the axis"),
        most("linear.nut_pressure", "Pressure in a cast nut", nut.value(), "N/mm2", u("nut_MPa")).worst(nut.at).basis("half of the threads carry"),
        least("linear.nut_hours", "Hours of work until a cast nut has 0.05 mm of play", hours.value(), "h", u("min_hours"))
            .worst(hours.at)
            .basis("wear 2e-7 mm3/Nm, way of the axis in a round without pause")
            .note("Wear of the own plastic is an assumption (trial P23). A new nut is cast in half an hour"),
        most("linear.whip", "Speed of a screw over its first critical speed", whip.value(), "x", 0.8)
            .worst(whip.at)
            .basis("shaft held at the motor and led at the far end, core of the thread"),
    ]
}

/// A ball screw is long from here on, mm. Shorter ones are cut from bars of 100 to 200 mm.
const LONG: f64 = 300.0;

/// Axes of the first line whose long ball screw gives way to a bought lead screw (planning/swaps.csv).
pub fn led_by_lead_screws(d: &Design) -> std::collections::BTreeSet<String> {
    const KEEPS: [&str; 1] = ["N04/Y3"]; // its nut would last 1,500 hours
    let away = super::first_line::away(d);
    (d.rows("Stages/ball_screws.csv").iter())
        .filter(|r| r["screw"].ends_with("x 10") && r.f("A_whole") > LONG)
        .flat_map(|r| {
            r["used_for"].split("; ").map(|u| u.split(' ').next().unwrap_or("").to_string()).collect::<Vec<_>>()
        })
        .filter(|a| !KEEPS.contains(&a.as_str()) && !away.contains(a.split('/').next().unwrap_or("")))
        .collect()
}

/// Long ball screws "to drawing" that a bought lead screw with a cast nut replaces: 8 mm, four starts of 2 mm.
fn bought_screws(d: &Design) -> Vec<Finding> {
    let (dia, lead, pitch, deep) = (8.0, 8.0, 2.0, 1.25);
    let u = |n: &str| of(d, n);
    let (stages, all, moments) = (d.rows("data/stages.csv"), d.rows("data/axes.csv"), d.rows("Stages/moments.csv"));
    let run = travel(d);
    let mid = dia - deep;
    let rise = lead / PI / mid;
    let mu = u("nut_mu") / u("thread_flank").to_radians().cos();
    let area = PI * mid * deep * u("loose_nut_mm") / pitch / 2.0;
    let (mut hours, mut torque, mut whip) = (Worst::least(), Worst::least(), Worst::most());
    let mut n = 0.0;
    let led = led_by_lead_screws(d);
    for r in d.rows("Stages/ball_screws.csv").iter().filter(|r| r["screw"].ends_with("x 10") && r.f("A_whole") > LONG) {
        for one in r["used_for"].split("; ") {
            let (axis, item) = one.split_once(' ').expect("an axis and its screw");
            if !led.contains(axis) {
                continue;
            }
            let same = |q: &&Row| &q["axis"] == axis && q["item"].trim() == item.trim();
            let (s, m) = (stages.iter().find(same).expect("a stage"), moments.iter().find(same).expect("its load"));
            let a = all.iter().find(|a| &a["axis"] == axis).expect("an axis");
            // the two tables of the study name different speeds for some of them: the faster one counts
            let speed = (s.f("rpm") * s.f("lead")).max(a.f("motor_rpm") * 10.0);
            let rpm = speed / lead;
            let kg = or0(m, "load_kg");
            let share = or0(a, "motors").max(1.0);
            let steady = 0.01 * kg * 9.81 + 3.0;
            let work = or0(a, "force_N") / share;
            let top = steady + work + kg / share * u("accel");
            let need = top * mid / 2000.0 * (rise + mu) / (1.0 - mu * rise);
            let (way, round_) = run.get(axis).copied().unwrap_or((0.0, 1.0));
            let slide = way / round_ * 3.6 * (1.0 + 1.0 / rise / rise).sqrt();
            // three times the wear that we expect, because the screw is rolled and not ground
            let wear = 3.0 * u("nut_wear") * (steady + work / 2.0) * slide / area;
            let free = s.f("rail_mm") / 1000.0;
            let core = (dia - 2.0 * deep) / 1000.0;
            let critical = 60.0 / 2.0 / PI * 3.927f64.powi(2) / free.powi(2) * (2.1e11 / 7850.0f64).sqrt() * core / 4.0;
            n += 1.0;
            hours.see(round(if wear > 0.0 { (u("nut_backlash") / wear).min(99_999.0) } else { 99_999.0 }, 0), axis);
            torque.see(round(gives(d, &s["motor"], rpm) / need, 1), axis);
            whip.see(round(rpm / critical, 2), axis);
        }
    }
    let swapped: f64 = (d.rows("../planning/swaps.csv").iter())
        .filter(|r| r["name"].ends_with("ball screw to drawing"))
        .map(|r| r.f("pieces"))
        .sum();
    let what = "bought lead screw, 8 mm, lead 8 mm, for long ball screws";
    vec![
        most("linear.bought_count", "Long screws in the plan of bought parts that no axis here asks for, or the other way", (swapped - n).abs(), "screws", 0.0)
            .worst(format!("{swapped:.0} in planning/swaps.csv, {n:.0} in Stages/ball_screws.csv"))
            .basis("the three results below hold for the screws that were counted here"),
        least("linear.bought_nut_hours", "Hours until the cast nut on a bought lead screw has 0.05 mm of play", hours.value(), "h", u("min_hours"))
            .worst(hours.at)
            .basis(format!("{what}. Three times the wear of the ground screw"))
            .note("Wear and the error of the rolled thread are not measured (trial P32). The control program corrects the error of each screw"),
        least("linear.bought_torque", "Torque of an unlucky own motor over the need of a bought lead screw", torque.value(), "x", 1.5)
            .worst(torque.at)
            .basis(what),
        most("linear.bought_whip", "Speed of a bought lead screw over its first critical speed", whip.value(), "x", 0.8)
            .worst(whip.at)
            .basis("shaft held at the motor and led at the far end, core of 5.5 mm"),
    ]
}

/// N for each um of one wheel.
struct Springs {
    stiff: f64,
    soft: f64,
}

/// Two small bearings with ten balls of 1.2 mm, a stud, two flanks, one after the other.
fn springs(d: &Design) -> Springs {
    let set = of(d, "preload_N");
    let ball = 5.0 * (set / 2.0) / 10.0;
    let bearing = 2.0 * 1.5 * (set / 2.0) / (0.436 * ball.powf(2.0 / 3.0) / 1.2f64.powf(1.0 / 3.0));
    let flanks = 2.0 * of(d, "flank_mm") * 60.0;
    // mm for one N of a stud that is thick up to a and has a neck from there to b
    let bend = |a: f64, thick: f64, b: f64, neck: f64| {
        let i = |q: f64| PI * q.powi(4) / 64.0;
        (a.powi(3) / i(thick) + (b.powi(3) - a.powi(3)) / i(neck)) / 3.0 / 2.1e5
    };
    let all = |stud: f64| 1.0 / (1.0 / bearing + 1000.0 * stud + 1.0 / flanks);
    Springs { stiff: all(bend(5.3, 6.0, 9.0, 5.0)), soft: all(bend(4.4, 6.0, 17.7, 5.0)) }
}

/// um that a pair of wheels moves when it is pushed towards the soft one.
fn sideways(w: &Wheels, k: &Springs, preload: f64) -> f64 {
    let lost = preload / k.stiff; // here the stiff wheel lets go
    let both = w.turn / (k.stiff + k.soft);
    if both <= lost { both } else { w.turn / k.soft - preload / k.soft }
}

/// Load that stays on a wheel when ways, wheels and warmth are all a little off.
fn preload(d: &Design) -> Vec<Finding> {
    let mut dice = Dice::new(11);
    let mut flat = |a: f64| (2.0 * dice.roll() - 1.0) * a;
    let set = of(d, "preload_N");
    let k = springs(d);
    let pair = 1.0 / (1.0 / k.stiff + 1.0 / k.soft);
    let push = process(d, "wheel_ms").recip() * 60.0 * 0.5 * 5.7 * 2.5 / 5.0; // N of the last passes on a way
    let n = 50_000;
    let mut left: Vec<f64> = (0..n)
        .map(|_| {
            // um. Both ways are ground in one clamping: errors of the bed are the same on both and leave the gap alone
            let ways = flat(push / 10.0) + flat(of(d, "ways_um"));
            let round_ = flat(of(d, "wheel_um")) + flat(of(d, "wheel_um"));
            let warm = 30.0 * 11.9e-6 * 1000.0 * flat(of(d, "warm_K"));
            set * (1.0 + flat(0.15)) + pair * (ways + round_ + warm)
        })
        .collect();
    left.sort_by(f64::total_cmp);
    let (low, high) = (left[n / 1000], left[n - n / 1000]);
    let off = (k.stiff / of(d, "stiff_N_um") - 1.0).abs().max((k.soft / of(d, "soft_N_um") - 1.0).abs());
    vec![
        least("linear.preload", "Load that stays on every wheel, 999 of 1000", round(low, 1), "N", 15.0)
            .worst(format!("a pair of wheels gives {pair:.1} N for each um"))
            .basis("ways, run-out of wheels and bearings, warmth and setting drawn 50,000 times, springs of bearing, stud and flank")
            .note("At zero a carriage has play of some um in that place, it does not fall off"),
        most("linear.preload_high", "Highest load over the one that the wheels are counted with, 999 of 1000", round(high / set / of(d, "preload_more"), 2), "x", 1.0)
            .worst(format!("{high:.0} N"))
            .basis("the same draws"),
        most("linear.springs", "Springs of the wheels here against those that the choice of the axes uses", round(100.0 * off, 0), "%", 10.0)
            .worst(format!("{:.1} and {:.1} N/um", k.stiff, k.soft))
            .basis("bearing, stud and flanks one after the other"),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn heavier_loads_live_shorter() {
        let d = Design::here();
        let (a, b) = (
            life(&d, &Wheels { lift: 10.0, side: 40.0, turn: 0.0 }),
            life(&d, &Wheels { lift: 20.0, side: 80.0, turn: 0.0 }),
        );
        assert!((a.0 / b.0 - 8.0).abs() < 1e-6 && (a.1 / b.1 - 8.0).abs() < 1e-6);
    }
}
