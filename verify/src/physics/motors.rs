//! Every motor with an electronic drive: what it can do, what hangs on it, and where its power comes from.

use std::collections::HashMap;
use std::f64::consts::PI;

use super::plan::Plan;
use super::values::Values;
use crate::table::{Design, Row, found, num};

pub const G: f64 = 9.81;
const STEEL: f64 = 7850.0; // kg/m³
const GRID: usize = 121; // points of a torque curve, 50 rpm apart
const STEP: f64 = 50.0;

/// Counts the program reckons with for one motor turn.
pub const TURN: [f64; 2] = [4000.0, 131072.0]; // step motor, servo

#[derive(Clone, Debug)]
pub struct Motor {
    pub name: String,
    pub machine: String,
    pub axis: String,
    pub kind: String,
    pub dir: char,
    pub turns: bool,  // a rotary axis: degrees instead of millimetres
    pub ganged: f64,  // motors that share one load
    pub counts: f64,  // of the program, for one radian of the motor
    pub per_mm: f64,  // counts for one mm or degree
    pub per_rad: f64, // m or rad of the load for one radian of the motor
    pub j: f64,       // kg·m², all that turns, seen by the motor
    pub kg: f64,
    pub weight: f64, // Nm at the motor
    pub drag: f64,   // Nm
    pub press: f64,  // Nm, force of the work, against every movement
    pub zone: f64,   // rad before the end where it acts
    pub loss: f64,   // 1/efficiency - 1
    pub still: f64,  // Nm at rest
    pub servo: bool,
    pub amps: f64,
    pub ohm: f64,
    pub iron: f64,  // W for each rad/s
    pub brake: f64, // Nm
    pub body_c: f64,
    pub body_r: f64,
    pub wind_c: f64,
    pub wind_r: f64,
    pub limit_c: f64,
    pub circuit: usize,
    pub gearing: String,
    pub force: f64, // N or Nm of the work on this motor
    pub rated_still: f64,
    pub points: Vec<(f64, f64)>, // torque curve of the data sheet
    curve: [f64; GRID],
}

pub struct Motors {
    pub all: Vec<Motor>,
    pub circuits: Vec<String>,
}

impl Motor {
    /// Largest torque at this speed. A step motor on less voltage loses its torque at a lower speed.
    pub fn can(&self, rpm: f64, volts: f64) -> f64 {
        let v = if self.servo { rpm } else { rpm * 48.0 / volts.max(1.0) } / STEP;
        let k = (v as usize).min(GRID - 2);
        let f = (v - k as f64).min(1.0);
        self.curve[k] * (1.0 - f) + self.curve[k + 1] * f
    }

    /// Counts to mm or degrees.
    pub fn mm(&self, rad: f64) -> f64 {
        rad * self.counts / self.per_mm
    }
}

/// What one motor turn moves: millimetres, or degrees for a rotary axis. Read from the words of the gearing.
pub fn travel(gearing: &str, turns: bool) -> f64 {
    let get = |p: &str| found(p, gearing).map(|v| num(&v));
    let way = if turns {
        360.0
    } else if let Some(v) = get(r"([\d.]+) mm lead").or(get(r"belt (\d+) mm/rev")) {
        v
    } else if let Some(module) = get(r"rack module (\d+) with") {
        PI * module * get(r"with (\d+) tooth").expect("teeth of a pinion")
    } else {
        PI * get(r"the (\d+) mm reel").unwrap_or_else(|| panic!("gearing {gearing}"))
    };
    way / get(r"(\d+):1").unwrap_or(1.0)
}

/// Share of the power that arrives, each stage by itself.
pub fn efficiency(gearing: &str, p: &Values) -> f64 {
    let mut e = 1.0;
    if gearing.contains("worm") {
        e *= p.get("worm.efficiency");
    } else if gearing.contains("gearbox") || gearing.contains("geared") {
        e *= p.get("gearbox.efficiency");
    }
    if gearing.contains("ball screw") {
        e *= p.get(if gearing.contains("screw 2 mm") { "fine_screw.efficiency" } else { "screw.efficiency" });
    } else if ["belt", "rack", "sprocket", "roll"].iter().any(|w| gearing.contains(w)) {
        e *= p.get("belt.efficiency");
    }
    e
}

/// The curve of the data sheet, and beyond its end a fall with the square of the speed.
pub fn falling(rpm: f64, points: &[(f64, f64)]) -> f64 {
    let last = points[points.len() - 1];
    if rpm > last.0 {
        return last.1 * (last.0 / rpm.max(1.0)).powi(2);
    }
    let i = points.iter().position(|p| p.0 >= rpm).unwrap_or(0).max(1);
    if points.len() == 1 {
        return last.1;
    }
    let (a, b) = (points[i - 1], points[i]);
    a.1 + (b.1 - a.1) * ((rpm - a.0) / (b.0 - a.0)).clamp(0.0, 1.0)
}

/// Turning mass of the ball screw, seen by the motor.
fn screw(r: &Row, way: f64) -> f64 {
    let Some(size) = found(r"([\d.]+) mm screw", &r["gearing"]).map(|v| num(&v)) else { return 0.0 };
    let lead = num(&found(r"([\d.]+) mm lead", &r["gearing"]).expect("lead of a screw"));
    PI / 32.0 * STEEL * (r.f("stroke") + 80.0) / 1000.0 * (size / 1000.0).powi(4) * (way / lead).powi(2)
}

impl Motors {
    pub fn new(d: &Design, plan: &Plan, p: &Values) -> Motors {
        let (kinds, axes) = (d.rows("../physics/motors.csv"), d.rows("data/axes.csv"));
        let listed = d.rows("Electrical/drives.csv");
        let kinds: HashMap<&str, &Row> = kinds.iter().map(|r| (&r["motor"], r)).collect();
        let axes: HashMap<&str, &Row> = axes.iter().map(|r| (&r["axis"], r)).collect();
        let listed: HashMap<&str, &Row> = listed.iter().map(|r| (&r["drive"], r)).collect();
        let mut circuits: Vec<String> = vec![];
        let mut all = vec![];
        for (m, c) in &plan.machines {
            for (a, x) in c.axes.iter().filter(|x| x.1.servo) {
                let r = axes[a.as_str()];
                let k = kinds[&r["motor"]];
                let gearing = &r["gearing"];
                let turns = &r["unit"] == "deg";
                let n = if r["note"].contains("ganged") { x.drives.len() as f64 } else { 1.0 };
                let way = travel(gearing, turns);
                let rotor = k.f("rotor_kgcm2") * 1e-4;
                let per_rad = if turns { way.to_radians() } else { way / 1000.0 } / (2.0 * PI);
                let kg = if turns { 0.0 } else { r.f("moved_kg") / n };
                // the table gives a turning load only as a multiple of the rotor
                let load = if turns { r.f("inertia_ratio") * rotor } else { kg * per_rad * per_rad + screw(r, way) };
                // belts and rollers have no guide, and data/forces.csv has their drag in its force
                let slide = if turns || &r["dir"] == "feed" {
                    0.0
                } else {
                    p.get("guide.friction") * kg * G + p.get("guide.drag") / n
                };
                let eta = efficiency(gearing, p);
                // a press meets its force at the end only
                let words = format!("{}{}", &r["note"], &r["force_source"]);
                let end = if r["note"].contains("full force only while") {
                    Some(1.0)
                } else {
                    found(r"over (?:the last|a) (\d+) mm", &words).map(|v| num(&v))
                };
                let share = p.get("motor.torque_share");
                let still = k.f("still_Nm");
                let points: Vec<(f64, f64)> = (k["curve"].split_whitespace())
                    .map(|q| q.split_once(':').map(|(a, b)| (num(a), num(b))).expect("torque curve"))
                    .collect();
                for drive in &x.drives {
                    let line = listed[drive.as_str()];
                    let circuit = &line["breaker"];
                    if !circuits.iter().any(|c| c == circuit) {
                        circuits.push(circuit.into());
                    }
                    all.push(Motor {
                        name: drive.clone(),
                        machine: m.clone(),
                        axis: a.clone(),
                        kind: r["motor"].into(),
                        dir: r["dir"].chars().next().unwrap_or(' '),
                        turns,
                        ganged: n,
                        counts: x.per_mm * way / (2.0 * PI),
                        per_mm: x.per_mm,
                        per_rad,
                        j: rotor + load,
                        kg,
                        weight: if &r["dir"] == "z" { kg * G * per_rad } else { 0.0 },
                        drag: slide * per_rad + p.get("motor.drag_share") * still,
                        press: r.f("force_N") / n * per_rad / eta,
                        zone: end.map_or(1e9, |mm| mm / 1000.0 / per_rad),
                        loss: 1.0 / eta - 1.0,
                        still: still * share,
                        servo: &k["kind"] == "servo",
                        amps: k.f("amps"),
                        ohm: k.f("ohm"),
                        iron: k.f("iron_W_krpm") / (1000.0 * PI / 30.0),
                        brake: if &line["brake"] == "yes" {
                            k.f("brake_Nm") * p.get("brake.torque_share")
                        } else {
                            0.0
                        },
                        body_c: k.f("body_J_K"),
                        body_r: k.f("body_K_W"),
                        wind_c: k.f("winding_J_K"),
                        wind_r: k.f("winding_K_W"),
                        limit_c: k.f("limit_C"),
                        circuit: circuits.iter().position(|c| c == circuit).unwrap(),
                        gearing: gearing.into(),
                        force: r.f("force_N") / n,
                        rated_still: still,
                        curve: std::array::from_fn(|i| falling(i as f64 * STEP, &points) * share),
                        points: points.clone(),
                    });
                }
            }
        }
        Motors { all, circuits }
    }

    /// Axes for which the program reckons with another gearing than the axis table. The drive would go to a wrong place.
    pub fn wrong_counts(&self) -> Vec<String> {
        let off = |m: &&Motor| (m.counts * 2.0 * PI / TURN[m.servo as usize] - 1.0).abs() > 2e-3;
        self.all.iter().filter(off).map(|m| m.axis.clone()).collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_a_gearing() {
        assert_eq!(travel("ball screw 5 mm lead", false), 5.0);
        assert_eq!(travel("belt 100 mm/rev with 15:1 worm gearbox", false), 100.0 / 15.0);
        assert_eq!(travel("5:1 planetary gearbox", true), 72.0);
        assert!((travel("rack module 1 with 25 tooth pinion", false) - 25.0 * PI).abs() < 1e-12);
    }

    #[test]
    fn a_torque_curve_goes_through_its_points() {
        let c = [(0.0, 2.0), (1000.0, 1.0)];
        assert_eq!(falling(0.0, &c), 2.0);
        assert_eq!(falling(500.0, &c), 1.5);
        assert_eq!(falling(2000.0, &c), 0.25);
    }
}
