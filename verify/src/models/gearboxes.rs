//! The small gearboxes of the rack drives: is the play small enough for the work of the axis, do they carry the load, do they take the shaft of the motor?

use crate::judge::{Finding, Worst, least, most, none, round};
use crate::models::motion::G;
use crate::table::{Design, found, num};

const SHAFT: f64 = 24.0; // mm, shaft of the 42 mm step motor in front of its flange, inputs/gearboxes.csv says what a gearbox takes
const RATED: f64 = 0.56; // Nm of the motors CS-42 and CS-42S up to 1,000 rpm
const DRAG: f64 = 20.0; // N, cables, seals and contacts
const RACK: f64 = 0.96; // pinion and rack, greased
const PRESSURE: f64 = 20.0; // degrees, pressure angle of the teeth

pub fn run(d: &Design) -> Vec<Finding> {
    let boxes = d.rows("inputs/gearboxes.csv");
    let axes = d.rows("data/axes.csv");
    let plays = d.rows("inputs/gear_play.csv");
    let (mut play, mut load) = (Worst::most(), Worst::least());
    let mut bad: Vec<String> = vec![];
    let mut n = 0;
    for m in d.rows("Parts/mechanics.csv").iter().filter(|m| &m["role"] == "gearbox") {
        let Some(b) = boxes.iter().find(|b| b["name"] == m["part_number"]) else { continue };
        let axis = &m["axis"];
        let x = axes.iter().find(|x| &x["axis"] == axis).expect("axis of a gearbox");
        let teeth = found(r"^rack module 1 with (\d+) tooth", &x["gearing"]).map(|t| num(&t));
        let front = b["front"].starts_with("drawing read");
        let Some(teeth) = teeth else {
            // bolted by its front to a bored plate, or not on a rack
            if !front {
                bad.push(format!("{axis}: nobody has read the drawing of the front of {}", &b["name"]));
            }
            continue;
        };
        n += 1;
        let r = teeth / 2.0; // mm, pitch radius at module 1
        let gap = b.f("play_arcmin") / 60.0 * std::f64::consts::PI / 180.0 * r;
        match plays.iter().find(|p| &p["axis"] == axis) {
            Some(p) => play.see(gap / p.f("allowed_mm"), axis),
            None => bad.push(format!("{axis}: no word about the play it may have")),
        }
        // force at the teeth: process, weight or friction, drag, and the start of the move at 0.5 m/s2
        let kg = x.f("moved_kg");
        let up = if &x["dir"] == "z" { kg * G } else { 0.02 * kg * G };
        let shared = if x["note"].contains("ganged") { x.f("motors").max(1.0) } else { 1.0 };
        let force = (x.f("force_N") + up + DRAG + 0.5 * kg) / shared;
        let out = force * r / 1000.0;
        let i = b.f("ratio");
        load.see(RATED * i * b.f("efficiency") * RACK / out, format!("{axis}, the motor"));
        load.see(b.f("most_Nm") / out, format!("{axis}, the gears"));
        let radial = b.f("radial_N");
        if radial > 0.0 {
            load.see(radial / (force / PRESSURE.to_radians().cos()), format!("{axis}, the shaft"));
        }
        let (from, to) = (b.f("shaft_from_mm"), b.f("shaft_to_mm"));
        if to > 0.0 && !(from..=to).contains(&SHAFT) {
            bad.push(format!("{axis}: {} takes a shaft of {from} to {to} mm", &b["name"]));
        }
    }
    vec![
        most("gearboxes.play", "Play of a gearbox at its rack over the play the axis may have", play.value(), "x", 1.0)
            .worst(play.at)
            .basis("play of the maker without load, at the pitch circle of the pinion, inputs/gear_play.csv")
            .note(format!("{n} rack drives. What an axis may have is partly an assumption")),
        least(
            "gearboxes.load",
            "Reserve of motor, gears and shaft of a rack drive",
            load.value().map(|v| round(v, 2)),
            "x",
            1.5,
        )
        .worst(load.at)
        .basis("weight, process force, 20 N of drag and 0.5 m/s2, efficiency and ratings of the maker"),
        none(
            "gearboxes.fit",
            "Gearboxes that do not fit motor or plate, or have no word about their play",
            "gearboxes",
            &bad,
            4,
        )
        .basis("shaft of 24 mm, range of the maker; a bored plate only for a front whose drawing was read"),
    ]
}
