//! The small gearboxes of the rack drives: is the play small enough for the work of the axis, do they carry the load, do they take the shaft of the motor?

use crate::judge::{Finding, Worst, least, most, none, round};
use crate::models::motion::G;
use crate::table::{Design, array, floats, found, num, text};

const SHAFT: f64 = 24.0; // mm, shaft of the 42 mm step motor in front of its flange, inputs/gearboxes.csv says what a gearbox takes
const RATED: f64 = 0.56; // Nm of the motors CS-42 and CS-42S up to 1,000 rpm
const DRAG: f64 = 20.0; // N, cables, seals and contacts
const RACK: f64 = 0.96; // pinion and rack, greased
const MESH: &str = "Gap between the pitch lines of the travel gear of N01 and its rack";
const PRESSURE: f64 = 20.0; // degrees, pressure angle of the teeth

/// The travel gear of N01 and its rack: how far the pitch circle stands from the pitch line, and do the threads in the sole plate meet the holes of the rack?
fn travel(d: &Design) -> Vec<Finding> {
    let parts = d.json("data/source.json");
    let part = |name: &str| {
        let p = array(&parts["N01"]["parts"]).iter().find(|p| text(&p["name"]) == name);
        let p = p.unwrap_or_else(|| panic!("no {name} in N01"));
        (floats(&p["centre"]), floats(&p["size"]))
    };
    let chosen = d.rows("Parts/choice.csv");
    let bought = |item: &str| {
        let r = chosen.iter().find(|r| &r["machine"] == "N01" && &r["item"] == item);
        r.unwrap_or_else(|| panic!("no choice for {item}"))["part_number"].to_string()
    };
    let (racks, gears) = (d.rows("inputs/racks.csv"), d.rows("inputs/pinions.csv"));
    let (rack_name, gear_name) = (bought("Travel rack"), bought("Travel pinion"));
    let rack = racks.iter().find(|r| r["name"] == rack_name);
    let gear = gears.iter().find(|r| r["part_number"] == gear_name);
    let (Some(rack), Some(gear)) = (rack, gear) else {
        return vec![most("gearboxes.mesh", MESH, None, "mm", 0.2).note("no sizes of rack or gear")];
    };
    let ((rc, rs), (pc, _)) = (part("Travel rack"), part("Travel pinion"));
    let back = rc[1] - rs[1] / 2.0;
    let radius = gear.f("module") * gear.f("teeth") / 2.0;
    let gap = pc[1] - (back + rack.f("pitch_line_mm")) - radius;
    let mut bad: Vec<String> = vec![];
    if gap < 0.02 {
        bad.push(format!("the teeth press on each other, {gap:.2} mm"));
    }
    if gear.f("module") != rack.f("module") {
        bad.push("rack and gear have another module".into());
    }
    for (i, k) in [(0, "length_mm"), (1, "high_mm"), (2, "width_mm")] {
        if (rs[i] - rack.f(k)).abs() > 0.1 {
            bad.push(format!("the rack is drawn with {} and has {} mm", rs[i], &rack[k]));
        }
    }
    let start = rc[0] - rs[0] / 2.0 + rack.f("first_hole_mm");
    let holes = d.rows("Units/feeds_holes.csv");
    let threads: Vec<_> =
        holes.iter().filter(|h| &h["machine"] == "N01" && h["what"].ends_with("travel rack")).collect();
    for i in 0..rack.f("holes") as usize {
        let at = [start + i as f64 * rack.f("hole_pitch_mm"), back + rack.f("hole_over_back_mm")];
        // a screw M6 in a hole of 7 mm has 0.5 mm to each side
        if !threads.iter().any(|h| (h.f("x") - at[0]).hypot(h.f("y") - at[1]) < 0.4) {
            bad.push(format!("no thread below hole {} of the rack", i + 1));
        }
    }
    vec![
        most("gearboxes.mesh", MESH, round(gap.abs(), 3), "mm", 0.2)
            .worst(format!("{gear_name} on {rack_name}"))
            .basis("pitch circle and pitch line of the makers' sheets, places of the design")
            .note("0.1 mm is drawn. It gives the teeth 0.07 mm of play"),
        none("gearboxes.rack", "Faults where the travel rack of N01 sits", "faults", &bad, 4)
            .basis("inputs/racks.csv against the boxes and threads of the design"),
    ]
}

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
    let mut out = travel(d);
    out.extend([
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
    ]);
    out
}
