//! The lathe cell of design/Lathe: bodies and moves, grinding of threads, seats and ways, heat, stiffness, accuracy, time and price.
//!
//! Heat: a band of heat that moves over a half space (Jaeger 1942), added up over the contact. Softening: the tempering
//! number of Hollomon and Jaffe. Chatter in turning: the lowest limit of Tlusty for a cut that meets its own waves again.
//! Coolant: litres for each kW as makers of grinding machines advise them, and the momentum of the air round the wheel.

use std::f64::consts::PI;

use super::beams::{ALUMINIUM, CARBIDE, Grid, MINERAL, Metal, P3, STEEL, Section};
use super::motorcell::{Cell, margins, shapes, tell};
use crate::judge::{Finding, Worst, least, most, round};
use crate::physics::values::Dice;
use crate::table::{Design, Row, num, numbers};

pub fn run(d: &Design) -> Vec<Finding> {
    look_at(d, 4)
}

/// Every fault on a line of its own.
pub fn every(d: &Design) -> bool {
    tell(&look_at(d, usize::MAX))
}

fn look_at(d: &Design, limit: usize) -> Vec<Finding> {
    let c = Cell::of(d, "Lathe");
    let mut out = shapes(&c, d, "turning", "lathe cell", false, limit).0;
    // a reader who looks at one result does not wait for the others
    let wants = |some: &[&str]| some.iter().any(|n| d.wants(&format!("turning.{n}")));
    if wants(&["shelf"]) {
        out.push(shelf(&c, d));
    }
    if wants(&["longest"]) {
        out.push(longest(d));
    }
    if wants(&["land", "clear"]) {
        out.extend(thread(d));
    }
    if wants(&["burn", "push"]) {
        out.extend(heat(d));
    }
    if wants(&["give", "chatter", "bore"]) {
        out.extend(stiff(&c, d));
    }
    if wants(&["seat", "lead"]) {
        out.extend(accuracy(d));
    }
    out.extend(drives(&c, d));
    if wants(&["coolant", "coolant_tools", "coolant_rise", "jet"]) {
        out.extend(coolant(d));
    }
    out.extend(safety(&c, d));
    out.extend(work(d));
    out.extend(price(d));
    out.retain(|f| d.wants(&f.id));
    out
}

pub fn p(d: &Design, name: &str) -> f64 {
    d.rows("Lathe/inputs/process.csv").iter().find(|r| &r["name"] == name).map_or(f64::NAN, |r| r.f("value"))
}

fn deep(d: &Design) -> f64 {
    d.rows("Linear/inputs/unit.csv").iter().find(|r| &r["name"] == "thread_deep").map_or(f64::NAN, |r| r.f("value"))
}

/// Diameter and lead of "10 x 5", and how many threads run side by side.
pub fn size(text: &str) -> (f64, f64, f64) {
    let v = numbers(text, &['x', ' ']);
    let (dia, lead) = (v[0], v[1]);
    (
        dia,
        lead,
        if lead > 9.0 {
            4.0
        } else if lead > 4.0 {
            2.0
        } else {
            1.0
        },
    )
}

/// The frame counts 1.5 times the weight and 100 N on each shelf panel.
fn shelf(c: &Cell, d: &Design) -> Finding {
    let stands = d.rows("Lathe/data/on_shelf.csv");
    let all: f64 = stands.iter().map(|r| r.f("kg")).sum();
    let own: f64 = c.parts.iter().map(|q| q.kg).sum::<f64>() + p(d, "coolant_l");
    let light = d.rows("Frame/light.csv");
    let mut low = Worst::least();
    for q in d.json("data/frame_source.json").as_array().into_iter().flatten() {
        let v = |i: usize| q[i].as_f64().unwrap_or(f64::NAN);
        if !q[0].as_str().is_some_and(|n| n.starts_with("Shelf panel")) || (v(3) + v(6) - 1384.0).abs() > 1.0 {
            continue;
        }
        let here = |x: f64, y: f64| (v(1)..v(1) + v(4)).contains(&x) && (v(2)..v(2) + v(5)).contains(&y);
        let n: f64 = stands.iter().filter(|r| here(r.f("x"), r.f("y"))).map(|r| r.f("kg") * 9.81).sum();
        if n > 0.0 {
            let load = light.iter().find(|r| num(&r["id"]) == v(9)).map_or(f64::NAN, |r| r.f("load_N"));
            // what the table of feet forgets of the parts counts here as well
            let n = n * (own / all).max(1.0);
            low.see(load / (1.5 * n + 100.0), format!("panel {} carries {n:.0} N of the cell", v(9)));
        }
    }
    least(
        "turning.shelf",
        "Load that the frame is designed for over the load of the cell, weakest shelf panel",
        low.value().map(|v| round(v, 2)),
        "x",
        0.98,
    )
    .worst(low.at)
    .basis("Frame/light.csv, with 1.5 times the weight and 100 N as for every machine")
}

/// The longest bar in the work list against the longest one that the moves were played with.
fn longest(d: &Design) -> Finding {
    let mut played = 0.0f64;
    for r in d.rows("Lathe/data/pieces.csv").iter().filter(|r| &r["piece"] == "bar" && r["motor"].contains("screw")) {
        let v = numbers(r["bodies"].trim_start_matches("rod "), &[' ']);
        played = played.max(v[3] - v[0]);
    }
    let mut most_ = Worst::most();
    for r in d.rows("Linear/data/bill.csv").iter() {
        most_.see(r.f("shaft_mm"), format!("{} {}", &r["axis"], &r["item"]));
    }
    most(
        "turning.longest",
        "Longest bar of the work list over the longest one that was played",
        most_.v / played,
        "x",
        1.0,
    )
    .worst(format!("{:.0} mm of {played:.0} mm, {}", most_.v, most_.at))
    .basis("Linear/data/bill.csv against the moves of Lathe/data/moves.csv")
}

// --- the shape of the thread

pub struct Groove {
    pub land: f64,  // mm of the bar that stays between two threads, along the screw
    pub root: f64,  // how much deeper or higher the bottom is than it should be
    pub clear: f64, // between the rest of the wheel and the bar
}

/// What a tilted wheel leaves of a bar when bar and carriage move along the thread. The wheel is bigger than the lead angle
/// allows it to be: it widens the groove. Everything in mm.
pub fn groove(dia: f64, lead: f64, starts: f64, wheel: f64, rib: f64, high: f64, deep: f64) -> Groove {
    let tilt = (lead / PI / (dia - deep)).atan();
    let (sin, cos) = tilt.sin_cos();
    let away = wheel + dia / 2.0 - deep;
    let flank = 15f64.to_radians().tan();
    // is a point of the bar, along x and at the angle a, inside the wheel?
    let inside = |r: f64, x: f64, a: f64, shoulder: bool| {
        let q = [x + lead * a / 2.0 / PI, r * a.cos() - away, r * a.sin()];
        let u = q[0] * cos - q[2] * sin; // the thread runs in the plane of the wheel
        let far = (dot(q, q) - u * u).sqrt();
        if shoulder {
            far < wheel - high && u.abs() < 5.0
        } else {
            far < wheel && u.abs() < rib / 2.0 + (wheel - far) * flank
        }
    };
    let turns: Vec<f64> = (-150..=150).map(|i| i as f64 * 0.004).collect();
    let half = |r: f64| {
        let cut = |x: f64| turns.iter().any(|a| inside(r, x, *a, false));
        let (mut lo, mut hi) = (0.0, 4.0);
        while hi - lo > 1e-4 {
            let m = (lo + hi) / 2.0;
            if cut(m) || cut(-m) { lo = m } else { hi = m }
        }
        lo
    };
    // the lowest point that the wheel reaches
    let (mut lo, mut hi) = (dia / 2.0 - 2.0 * deep, dia / 2.0);
    while hi - lo > 1e-4 {
        let m = (lo + hi) / 2.0;
        if turns.iter().any(|a| inside(m, 0.0, *a, false)) { hi = m } else { lo = m }
    }
    let mut clear = f64::INFINITY;
    for a in &turns {
        for x in (-50..=50).map(|i| i as f64 * 0.1) {
            let mut r = dia / 2.0;
            while !inside(r, x, *a, true) && r < dia / 2.0 + 0.4 {
                r += 0.01;
            }
            clear = clear.min(r - dia / 2.0);
        }
    }
    Groove { land: lead / starts - 2.0 * half(dia / 2.0), root: hi - (dia / 2.0 - deep), clear }
}

fn dot(a: P3, b: P3) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn thread(d: &Design) -> Vec<Finding> {
    let mut sizes: Vec<String> = d.rows("Linear/data/bill.csv").iter().map(|r| r["size"].to_string()).collect();
    sizes.sort();
    sizes.dedup();
    let (mut land, mut clear) = (Worst::least(), Worst::least());
    for s in &sizes {
        let (dia, lead, starts) = size(s);
        let rib = p(d, if lead < 3.0 { "rib_fine_mm" } else { "rib_mm" });
        for wheel in ["wheel_mm", "wheel_worn_mm"] {
            let g = groove(dia, lead, starts, p(d, wheel) / 2.0, rib, p(d, "rib_high_mm"), deep(d));
            let at = format!("screw {s}, wheel {:.0} mm", p(d, wheel));
            land.see(g.land, at.clone());
            clear.see(g.clear.min(0.4 - g.root.abs() * 10.0), at);
        }
    }
    vec![
        least(
            "turning.land",
            "Steel that stays between two threads at the outside",
            land.value().map(|v| round(v, 3)),
            "mm",
            0.3,
        )
        .worst(land.at)
        .basis("every point of the bar against the tilted wheel while bar and carriage follow the thread")
        .note("The nut is cast round its screw, so the exact shape of the flank does not matter"),
        least(
            "turning.clear",
            "Gap between the rest of the wheel and the bar while the rib grinds",
            clear.value().map(|v| round(v, 3)),
            "mm",
            0.1,
        )
        .worst(clear.at)
        .basis("the same, with the rest of the wheel. Counts less if the bottom of the thread is wrong"),
    ]
}

// --- heat

pub const K: f64 = 42.0; // W/mK, C45 and bearing steel, hard
pub const ALPHA: f64 = 1.17e-5; // m2/s

/// Bessel function K0(z) times exp(z - lift), by its integral.
fn k0(z: f64, lift: f64) -> f64 {
    let end = (1.0 + 40.0 / z).acosh();
    let n = 160;
    let h = end / n as f64;
    (0..n).map(|i| (lift - z * ((i as f64 + 0.5) * h).cosh()).exp()).sum::<f64>() * h
}

/// Hottest place in K over the rest at a depth z under a band of heat. q: mean W/m2, long: m, v: m/s. The heat rises to the front edge.
pub fn band(q: f64, long: f64, v: f64, z: f64) -> f64 {
    let n = 160;
    let step = long / n as f64;
    let mut top = 0.0f64;
    for i in 0..60 {
        let x = -0.8 * long + 1.8 * long * i as f64 / 60.0;
        let mut t = 0.0;
        for j in 0..n {
            let s = (j as f64 + 0.5) * step;
            let far = x - s; // the band moves towards +x
            let r = (far * far + z * z).sqrt().max(step * 0.18);
            t += 2.0 * q * s / long * k0(v * r / 2.0 / ALPHA, -v * far / 2.0 / ALPHA) * step;
        }
        top = top.max(t / PI / K);
    }
    top
}

/// Temperature in C that softens as much in one hour as t in C does in a time in s.
pub fn hour(t: f64, seconds: f64) -> f64 {
    (t + 273.0) * (20.0 + (seconds / 3600.0).log10()) / 20.0 - 273.0
}

const WAY: f64 = 5.7; // mm of wheel that touch both flanks of a way, as in Lathe/src/work.py

/// W at a dull wheel: while a thread is ground, and while a way of a linear unit is ground.
fn grinding(d: &Design) -> (f64, f64) {
    let g = |n: &str| p(d, n);
    let energy = g("energy_J") * g("dull") * 1000.0;
    (energy * g("ae_mm") * g("work_ms") * (g("rib_mm") + 0.2), energy * g("way_ae_mm") * g("way_ms") * WAY)
}

/// How many of our own pumps the cell has whose name starts like this.
fn pumps(d: &Design, name: &str) -> f64 {
    let parts = d.rows("Lathe/data/parts.csv");
    parts.iter().filter(|r| &r["material"] == "M36A" && r["name"].starts_with(name)).count() as f64
}

/// What the wheel and the tools need in coolant, and what our pumps bring there.
fn coolant(d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let duty = d.rows("Motors/made/duty.csv");
    let gives = |key: &str| duty.iter().find(|r| &r["key"] == key).map_or(f64::NAN, |r| r.f("gives"));
    // the calculation of the pumps counts on this many, so a pump that is not drawn takes its share away
    let drawn = |name: &str| pumps(d, name);
    let wheel = gives("coolant_flow") * (drawn("Coolant pump") / g("coolant_pumps")).min(1.0);
    let tools = gives("coolant_tools") * drawn("Tool coolant pump").min(1.0);
    let (thread, way) = grinding(d);
    let (hard, what) = if way > thread { (way, "a way of a linear unit") } else { (thread, "a thread") };
    let mut cut = Worst::least();
    let turned = d.rows("Lathe/inputs/turned.csv");
    let drill = turned.iter().find(|r| &r["name"] == "speed_drill").map_or(f64::NAN, |r| r.f("value"));
    let most_drill = turned.iter().find(|r| &r["name"] == "drill_watts").map_or(f64::NAN, |r| r.f("value"));
    let turn = |press: f64, deep: f64, speed: f64| press * deep * g("feed_mm") * speed / 60.0;
    // both bores of the tool nozzle are always open and share the flow by their area
    let area = |n: &str| g(n).powi(2);
    let share = |n: &str| area(n) / (area("coolant_turn_mm") + area("coolant_drill_mm"));
    let mut jet_of = |bore: &str, watts: f64, what: String| {
        let (gets, wants) = (tools * share(bore), watts / 1000.0 * g("coolant_cut"));
        cut.see(gets / wants, format!("{what}: {watts:.0} W want {wants:.2} l/min, {gets:.2} come"));
    };
    jet_of("coolant_turn_mm", turn(g("press_steel"), g("cut_steel_mm"), g("speed_steel")), "turning steel".into());
    jet_of("coolant_turn_mm", turn(g("press_alu"), g("cut_alu_mm"), g("speed_alu")), "turning aluminium".into());
    // over the whole lip of a drill the speed is half of that at its edge
    let hot = turn(g("press_steel"), g("drill_mm") / 4.0, drill).min(most_drill);
    jet_of("coolant_drill_mm", hot, format!("a drill of {:.0} mm in steel", g("drill_mm")));
    let need = hard / 1000.0 * g("coolant_grind");
    let rise = hard / (wheel / 60.0 * 4180.0);
    let bore = g("coolant_nozzle_mm");
    let jet = wheel / 6e4 / (PI * (bore / 2000.0).powi(2));
    // the coolant brings at least the momentum of the air that turns with the wheel
    let least_jet = g("wheel_ms") * (1.2 * g("air_layer_mm") / (1000.0 * bore)).sqrt();
    vec![
        least("turning.coolant", "Coolant at the wheel over what the heaviest grinding pass needs", round(wheel / need, 2), "x", 1.0)
            .worst(format!("{what}: {hard:.0} W want {need:.2} l/min, {wheel:.2} come"))
            .basis(format!("2 US gallons a minute for each horsepower, dull wheel, both pumps in step, filter due for a change. By the lower rule of 1.5 gallons it is {:.2} x", wheel / need / 0.75))
            .note("Flow of our own pumps from Motors/made/duty.csv, calculated and not measured"),
        least("turning.coolant_tools", "Coolant at the turret over what the heaviest cut needs", cut.value().map(|v| round(v, 2)), "x", 1.0)
            .worst(cut.at)
            .basis("0.5 US gallons a minute for each horsepower, a quarter of it reserve. Two jets out of one nozzle, Lathe/src/jets.py follows them. Thick drills run slower: drill_watts in Lathe/inputs/turned.csv"),
        most("turning.coolant_rise", "Coolant gets warmer in one pass over the heaviest grinding", round(rise, 1), "K", g("warm_K"))
            .worst(format!("{hard:.0} W into {wheel:.2} l/min"))
            .basis("all heat goes into the coolant. Limit: warm_K, with which the accuracy of a thread is calculated"),
        least("turning.jet", "Speed of the coolant at the nozzle over what gets through the air round the wheel", round(jet / least_jet, 1), "x", 1.0)
            .worst(format!("{jet:.1} m/s, {least_jet:.1} are needed"))
            .basis(format!("momentum of {:.0} mm of air at {:.0} m/s", g("air_layer_mm"), g("wheel_ms")))
            .note("Books want a jet as fast as 0.6 to 1 of the wheel, so that as much as possible gets into the contact. That takes more than 1 bar, which this pump cannot give together with the flow. Trial P22 looks for burn"),
    ]
}

fn heat(d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let hot = g("energy_J") * 1e9 * g("dull") * g("into_work");
    let mut top = Worst::most();
    // share: of the infeed that this face feels. below: mm of steel that later passes still take away. land: a narrow piece
    // between two threads cannot carry its heat away sideways, its other flank acts like a mirror
    let mut see = |what: &str, ae: f64, v: f64, dia: f64, share: f64, below: f64, land: f64, passes: f64| {
        let long = (ae * dia).sqrt() / 1000.0;
        let q = hot * share * ae / 1000.0 * v / long;
        let t =
            30.0 + band(q, long, v, below / 1000.0) + if land > 0.0 { band(q, long, v, land / 1000.0) } else { 0.0 };
        top.see(round(hour(t, long / v * passes), 0), format!("{what}: {t:.0} C for {:.0} ms", long / v * 1000.0));
    };
    let flank = 15f64.to_radians().sin();
    for dia in [8.0, 10.0] {
        let e = 1.0 / (1.0 / g("wheel_mm") + 1.0 / dia);
        for (stage, ae, below, passes) in
            [("first passes", g("ae_mm"), g("left_mm"), 5.0), ("last passes", g("ae_last_mm"), 0.0, g("spark") + 5.0)]
        {
            see(
                &format!("bottom of a thread or seat on {dia:.0} mm, {stage}"),
                ae,
                g("work_ms"),
                e,
                1.0,
                below,
                0.0,
                passes,
            );
            see(&format!("flanks on {dia:.0} mm, {stage}"), ae, g("work_ms"), e, flank, 0.0, 0.3, passes);
        }
    }
    // the flanks of a way stand at 45 degrees to the wheel
    let r2 = 0.5f64.sqrt();
    see("way", g("way_ae_mm") * r2, g("way_ms"), g("small_mm") / r2, 1.0, 0.0, 0.0, g("spark") + 5.0);
    let cut = grinding(d).0;
    let push = cut / g("wheel_ms") * g("normal");
    vec![
        most("turning.burn", "Hour of tempering that softens the ground steel as much as grinding does", top.value(), "C", 250.0)
            .worst(top.at)
            .basis("moving band of heat with a dull wheel, number of Hollomon and Jaffe with C = 20")
            .note("Hard bar was tempered at 150 to 200 C. At 250 C it loses about 3 HRC, in a skin of some hundredths. Trial P22 looks for burn with acid"),
        most("turning.push", "Force of the wheel on the bar", round(push, 1), "N", 15.0)
            .worst(format!("{cut:.0} W at the wheel"))
            .basis("energy, removal and speed of inputs/process.csv, dull wheel"),
    ]
}

// --- how far the machine gives way

mod spring {
    pub const RAIL20: f64 = 187e6; // as in chatter.rs
    pub const RAIL15: f64 = 130e6;
    pub const FRONT: f64 = 120e6; // one bearing 7010 with preload, across
    pub const REAR: f64 = 60e6;
    pub const DRIVE_Z: f64 = 35e6; // ball nut 1610, pair 7001 and the screw between them
    pub const DRIVE_X: f64 = 20e6; // the same for 1204
    pub const TURRET: f64 = 40e6; // one bearing 6004, across
    pub const PIN: f64 = 30e6; // the pin that locks the disc
    pub const PAD: f64 = 60e6; // one bronze pad of 8 mm on the front plate, along the bed. The springs keep it pressed
    pub const SEAT: (f64, f64) = (3e8, 1.5e5); // housing of the turret on the slide, and Nm for one radian
    pub const COLLET: (f64, f64) = (2e8, 5e4); // across, and Nm for one radian
    pub const FOOT: f64 = 1.5e6;
}

struct Lathe {
    grid: Grid,
    tool: usize,
    work: usize,
}

/// Tips of the turning tools from the middle of the disc, and the line of drill and boring bar. Drawn in design/Lathe/src/cell.py.
const REACH: f64 = 80.0;
const LINE: f64 = 50.0;

/// The lathe while it turns the free end of a bar that stands `stick` mm out of the collet. bore: mm of the boring bar that stand free.
fn frame(c: &Cell, dia: f64, stick: f64, metal: Metal, bore: Option<f64>, soft: f64) -> Lathe {
    let m = |v: P3| v.map(|x| x / 1000.0);
    let k6 = |x: f64, y: f64, z: f64| [x * soft, y * soft, z * soft, 0.0, 0.0, 0.0];
    let mid = |n: &str| c.middle(n);
    let end = c.bounds("Collet nut").1[0] + 3.0 + stick;
    let (axis_y, axis_z) = (mid("Work spindle")[1], mid("Work spindle")[2]);
    // the carriage stands so that the tool touches the end of the bar
    let disc_y = mid("Turret disc")[1];
    let (dz, dx) = match bore {
        None => (end - c.bounds("Tool turn").0[0], axis_y - dia / 2.0 - REACH - disc_y),
        Some(_) => (end - c.bounds("Tool bore").0[0], axis_y - LINE - disc_y),
    };
    let z = |n: &str| [mid(n)[0] + dz, mid(n)[1], mid(n)[2]];
    let x = |n: &str| [mid(n)[0] + dz, mid(n)[1] + dx, mid(n)[2]];
    let (bed, head, plate) = (mid("Bed"), mid("Head base"), z("Carriage"));
    let mut at: Vec<P3> = vec![];
    let mut node = |p: P3| {
        at.push(m(p));
        at.len() - 1
    };
    let (left, right) = (z("Z block")[0].min(z("Z block 3")[0]), z("Z block")[0].max(z("Z block 3")[0]));
    let (left, right) = if right - left < 5.0 { (left, z("Z block 2")[0]) } else { (left, right) };
    let mut xs = [head[0], left.max(head[0] + 20.0), right, mid("Tail plate")[0], c.bounds("Bed").1[0]];
    xs.sort_by(f64::total_cmp);
    let beds: Vec<usize> = xs.iter().map(|q| node([*q, bed[1], bed[2]])).collect();
    let cons = node([head[0], axis_y, bed[2]]);
    let foot = node([head[0], axis_y, head[2]]);
    let top = node([head[0], axis_y, axis_z]);
    let front = (mid("Work spindle bearing")[0] + mid("Work spindle bearing 2")[0]) / 2.0;
    let rear = mid("Work spindle bearing 3")[0];
    let (front, rear) = (front.max(rear), front.min(rear));
    let sr = node([rear, axis_y, axis_z]);
    let sf = node([front, axis_y, axis_z]);
    let nose = node([end - 3.0 - stick, axis_y, axis_z]);
    let grip = node([end - 3.0 - stick, axis_y, axis_z]);
    let work = node([end, axis_y, axis_z]);
    let slide_p = x("Cross slide");
    let ys = [mid("Rail seat")[1], bed[1], mid("Rail seat 2")[1], slide_p[1].max(mid("Rail seat 2")[1] + 20.0)];
    let car: Vec<usize> = ys.iter().map(|y| node([plate[0], *y, plate[2]])).collect();
    let slide = node(slide_p);
    // the housing holds the disc between its two bearings. Its own middle would move with every ear for a screw
    let seat: P3 = std::array::from_fn(|i| (x("Turret bearing")[i] + x("Turret bearing 2")[i]) / 2.0);
    let house = node(seat);
    let back = node(x("Turret bearing 2"));
    let disc = node(x("Turret disc"));
    let (rim, tip) = match bore {
        None => (node([end, axis_y - dia / 2.0 - 30.0, axis_z]), node([end, axis_y - dia / 2.0, axis_z])),
        Some(long) => (node([end + long, axis_y, axis_z]), node([end, axis_y, axis_z])),
    };
    let mut g = Grid::new(at);
    let (ux, uz) = ([1.0, 0.0, 0.0], [0.0, 0.0, 1.0]);
    g.tag = "bed";
    let tube = |w: f64, h: f64| Section::tube(STEEL, w, h, 0.006).with(Section::bar(MINERAL, w - 0.012, 0.03));
    beds.windows(2)
        .filter(|w| g.at[w[1]][0] - g.at[w[0]][0] > 1e-3)
        .map(|w| (w[0], w[1]))
        .collect::<Vec<_>>()
        .iter()
        .for_each(|(a, b)| g.beam(*a, *b, &tube(0.3, 0.1), uz));
    g.beam(beds[0], cons, &Section::tube(STEEL, 0.18, 0.1, 0.006).with(Section::bar(MINERAL, 0.168, 0.088)), uz);
    g.tag = "feet";
    for n in 1..=9 {
        let name = if n == 1 { "Foot".to_string() } else { format!("Foot {n}") };
        let q = mid(&name);
        let near = beds.iter().chain([&cons]).copied().min_by(|a, b| {
            let far = |i: usize| (g.at[i][0] - q[0] / 1000.0).abs() + (g.at[i][1] - q[1] / 1000.0).abs();
            far(*a).total_cmp(&far(*b))
        });
        g.spring(None, near.unwrap(), m(q), k6(spring::FOOT * 0.3, spring::FOOT * 0.3, spring::FOOT));
    }
    g.tag = "headstock";
    g.rigid(cons, foot);
    g.beam(foot, top, &Section::tube(ALUMINIUM, 0.14, 0.145, 0.02), ux);
    g.spring(Some(top), sf, g.at[sf], k6(2.0 * spring::FRONT, 2.0 * spring::FRONT, 2.0 * spring::FRONT));
    g.spring(Some(top), sr, g.at[sr], [1e5, spring::REAR * soft, spring::REAR * soft, 1e3, 0.0, 0.0]);
    g.tag = "spindle";
    let spin = Section::round(STEEL, 0.05, 0.027);
    g.beam(sr, sf, &spin, uz);
    g.beam(sf, nose, &spin, uz);
    g.tag = "collet";
    let (a, t) = (spring::COLLET.0 * soft, spring::COLLET.1 * soft * (dia / 26.0).powi(2));
    g.spring(Some(nose), grip, g.at[grip], [a, a, a, t, t, t]);
    g.tag = "bar";
    g.beam(grip, work, &Section::round(metal, dia / 1000.0, 0.0), uz);
    // carriage on its four blocks, slide on its four, turret
    g.tag = "Z blocks and nut";
    for n in ["Z block", "Z block 2", "Z block 3", "Z block 4"] {
        let q = z(n);
        let on = if q[1] < bed[1] { car[0] } else { car[2] };
        let bed_at = *beds
            .iter()
            .min_by(|a, b| (g.at[**a][0] - q[0] / 1000.0).abs().total_cmp(&(g.at[**b][0] - q[0] / 1000.0).abs()))
            .unwrap();
        g.spring(Some(bed_at), on, m(q), k6(0.0, spring::RAIL20, spring::RAIL20));
    }
    g.spring(Some(beds[1]), car[1], m(z("Z nut")), k6(spring::DRIVE_Z, 0.0, 0.0));
    g.tag = "carriage";
    let plate_s = Section::bar(STEEL, 0.229, 0.02);
    car.windows(2).for_each(|w| g.beam(w[0], w[1], &plate_s, uz));
    g.tag = "X blocks and nut";
    for n in ["Cross block", "Cross block 2", "Cross block 3", "Cross block 4"] {
        g.spring(Some(car[3]), slide, m(x(n)), k6(spring::RAIL15, 0.0, spring::RAIL15));
    }
    g.spring(Some(car[3]), slide, m(x("X nut")), k6(0.0, spring::DRIVE_X, 0.0));
    g.tag = "turret";
    let (a, r) = (spring::SEAT.0 * soft, spring::SEAT.1 * soft);
    g.spring(Some(slide), house, m(seat), [a, a, a, r, r, r]);
    let t = spring::TURRET;
    g.spring(Some(house), back, m(x("Turret bearing 2")), k6(t, t, t));
    g.spring(Some(house), disc, m(x("Turret bearing")), k6(t, t, t));
    g.spring(Some(house), disc, m(x("Turret lock")), k6(0.0, spring::PIN, spring::PIN));
    // four pads at the corners of the turret pads
    let (lo, hi) = c.bounds("Turret pads");
    for (py, pz) in [(lo[1], lo[2]), (lo[1], hi[2]), (hi[1], lo[2]), (hi[1], hi[2])] {
        let inward = |v: f64, mid: f64| v + 4.0 * (mid - v).signum();
        let q = [lo[0] + dz, inward(py, disc_y) + dx, inward(pz, axis_z)];
        g.spring(Some(house), disc, m(q), k6(spring::PAD, 0.0, 0.0));
    }
    g.beam(back, disc, &Section::round(STEEL, 0.02, 0.0), uz);
    g.rigid(disc, rim);
    g.tag = "tool";
    let shank = if bore.is_some() { Section::round(CARBIDE, 0.008, 0.0) } else { Section::bar(STEEL, 0.012, 0.012) };
    g.beam(rim, tip, &shank, uz);
    // the parts that are not beams hang on the nearest place of their group
    let hang = |g: &mut Grid, group: &str, on: &[usize], by: P3| {
        for q in c.parts.iter().filter(|q| {
            q.group == group
                && !["Bed", "Bed filling", "Console", "Console filling", "Carriage", "Tray", "Cabinet"]
                    .contains(&q.name.as_str())
        }) {
            let p = m(std::array::from_fn(|i| (q.lo[i] + q.hi[i]) / 2.0 + by[i]));
            if group == "base"
                && !["Head", "Work", "Motor", "Rail seat", "Bed rail"].iter().any(|n| q.name.starts_with(n))
            {
                continue;
            }
            let far = |i: usize| dot(sub(g.at[i], p), sub(g.at[i], p));
            let near = *on.iter().min_by(|a, b| far(**a).total_cmp(&far(**b))).unwrap();
            g.mass(near, p, q.kg, std::array::from_fn(|i| (q.hi[i] - q.lo[i]) / 1000.0));
        }
    };
    let base: Vec<usize> = beds.iter().chain([&foot, &top]).copied().collect();
    hang(&mut g, "base", &base, [0.0; 3]);
    hang(&mut g, "Z", &car, [dz, 0.0, 0.0]);
    hang(&mut g, "Rest", &car[3..], [dz, 0.0, 0.0]);
    hang(&mut g, "X", &[slide, house], [dz, dx, 0.0]);
    hang(&mut g, "B", &[slide], [dz, dx, 0.0]);
    hang(&mut g, "Turret", &[disc], [dz, dx, 0.0]);
    // what turns with the spindle rests on both bearings by the law of the lever. On the nearer one alone, 7 mm more of
    // spindle would move 2.5 kg from one bearing to the other
    for q in c.parts.iter().filter(|q| q.group == "C") {
        let p: P3 = m(std::array::from_fn(|i| (q.lo[i] + q.hi[i]) / 2.0));
        let share = ((p[0] - g.at[sr][0]) / (g.at[sf][0] - g.at[sr][0])).clamp(0.0, 1.0);
        let size = std::array::from_fn(|i| (q.hi[i] - q.lo[i]) / 1000.0);
        for (on, part) in [(sf, share), (sr, 1.0 - share)] {
            let place = [g.at[on][0], p[1], p[2]];
            g.mass(on, place, q.kg * part, size);
        }
    }
    let tail = g.at[beds[3]];
    g.mass(beds[3], [tail[0], tail[1], tail[2] + 0.15], c.load("Tail"), [0.3, 0.35, 0.15]);
    Lathe { grid: g, tool: tip, work }
}

fn sub(a: P3, b: P3) -> P3 {
    std::array::from_fn(|i| a[i] - b[i])
}

/// Widest cut in m that is calm at every speed. ks: N/m2, n: away from the work across the cut, f: force on the tool for ks b h.
/// rub: N/m, the flank that rubs on the waves damps by rub * width / speed (Tyler, Troutman and Schmitz 2016). v: m/s.
pub fn calm(swings: &[[f64; 4]], damping: f64, ks: f64, n: P3, f: P3, rub: f64, v: f64) -> f64 {
    let mut lines = vec![];
    let mut hz = 5.0;
    while hz < 12_000.0 {
        let w = 2.0 * PI * hz;
        let (mut a, mut b) = ((0.0, 0.0), (0.0, 0.0));
        for s in swings {
            let (re, im) = (s[0] * s[0] - w * w, 2.0 * damping * s[0] * w);
            let q = re * re + im * im;
            let u = [s[1], s[2], s[3]];
            let (pf, pn) = (dot(u, n) * dot(u, f) / q, dot(u, n) * dot(u, n) / q);
            a = (a.0 + pf * re, a.1 - pf * im);
            b = (b.0 + pn * re, b.1 - pn * im);
        }
        lines.push((w, a, b));
        hz *= 1.003;
    }
    let steady = |wide: f64| {
        let c = rub * wide / v;
        lines.iter().all(|(w, a, b)| {
            // a / (1 + i w c b)
            let (p, q) = (1.0 - w * c * b.1, w * c * b.0);
            2.0 * ks * wide * (a.0 * p + a.1 * q) / (p * p + q * q) > -1.0
        })
    };
    let (mut lo, mut hi) = (0.0, 0.02);
    while hi - lo > 1e-6 {
        let m = (lo + hi) / 2.0;
        if steady(m) { lo = m } else { hi = m }
    }
    lo
}

fn swings(l: &Lathe) -> Vec<[f64; 4]> {
    let g = &l.grid;
    let (a, b) = (g.at[l.tool], g.at[l.work]);
    (g.modes().iter())
        .filter(|m| m.0 < 2.0 * PI * 20_000.0)
        .map(|(w, s)| {
            let (p, q) = (g.moves(l.tool, a, s), g.moves(l.work, b, s));
            [*w, p[0] - q[0], p[1] - q[1], p[2] - q[2]]
        })
        .collect()
}

fn stiff(c: &Cell, d: &Design) -> Vec<Finding> {
    let cases = [
        ("steel 26 x 90", 26.0, 90.0, STEEL, "steel"),
        ("steel 6 x 20", 6.0, 20.0, STEEL, "steel"),
        ("aluminium 26 x 90", 26.0, 90.0, ALUMINIUM, "alu"),
        ("aluminium 8 x 25", 8.0, 25.0, ALUMINIUM, "alu"),
    ];
    let (mut give, mut turn, mut inside) = (Worst::most(), Worst::least(), Worst::least());
    for (name, dia, stick, metal, kind) in cases {
        let l = frame(c, dia, stick, metal, None, 0.85);
        let g = &l.grid;
        let (a, b) = (g.at[l.tool], g.at[l.work]);
        let ks = p(d, &format!("press_{kind}")) * 1e6;
        let depth = p(d, &format!("cut_{kind}_mm"));
        // the last cut, all three forces. A thin chip presses more for its size
        let force =
            ks * 1e-6 * p(d, "last_feed_mm") * p(d, "last_mm") * (p(d, "feed_mm") / p(d, "last_feed_mm")).powf(0.25);
        let mut f = vec![0.0; g.size()];
        for (way, share) in [(1, 0.5), (2, 1.0), (0, 0.3)] {
            let n = force * share * if way == 0 { 1.0 } else { -1.0 };
            g.load(l.tool, a, way, n, &mut f);
            g.load(l.work, b, way, -n, &mut f);
        }
        let u = g.solve(&f);
        let off = (g.moves(l.tool, a, &u)[1] - g.moves(l.work, b, &u)[1]).abs() * 2e6;
        give.see(off, format!("{name}, {force:.0} N"));
        let along = calm(&swings(&l), 0.02, ks, [1.0, 0.0, 0.0], [0.5, -0.2, -1.0], 0.0, 1.0) * 1000.0;
        turn.see(along / depth, format!("{name}: calm up to {along:.2} mm, used {depth} mm"));
    }
    // thick parts are bored, they stand out a little more than they are long
    for (name, metal, kind) in [("steel", STEEL, "steel"), ("aluminium", ALUMINIUM, "alu")] {
        let free = p(d, "bore_long_mm") * 2.0 / 3.0 + 4.0;
        let l = frame(c, 26.0, 50.0, metal, Some(free), 0.85);
        let ks = p(d, &format!("press_{kind}")) * 1e6;
        // a sharp tip that cuts to the side: the chip is as thick along the bore as across it
        let r2 = 0.5f64.sqrt();
        let calm_ = calm(&swings(&l), 0.02, ks, [r2, -r2, 0.0], [0.3, -0.3, -1.0], 0.0, 1.0) * 1000.0 * r2;
        inside.see(
            calm_ / p(d, "bore_cut_mm"),
            format!("{name}: calm up to {calm_:.2} mm, used {} mm, bar free by {free:.0} mm", p(d, "bore_cut_mm")),
        );
    }
    vec![
        most(
            "turning.give",
            "Change of diameter by the force of the last cut",
            give.value().map(|v| round(v, 1)),
            "um",
            10.0,
        )
        .worst(give.at)
        .basis("bed, headstock, spindle, collet, bar, carriage and turret as beams and springs, springs at 85 %")
        .note("The probe on the turret measures each part, and the next pass takes the difference off"),
        least(
            "turning.chatter",
            "Depth without chatter over the depth that is used, along the bar",
            turn.value().map(|v| round(v, 2)),
            "x",
            1.4,
        )
        .worst(turn.at)
        .basis("lowest limit of Tlusty over all vibrations, 2 % damping, no help from the rubbing flank"),
        least(
            "turning.bore",
            "Depth without chatter over the depth that is used, inside a bore",
            inside.value().map(|v| round(v, 2)),
            "x",
            1.4,
        )
        .worst(inside.at)
        .basis("the same with a carbide bar of 8 mm"),
    ]
}

// --- accuracy

fn accuracy(d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let mut dice = Dice::new(7);
    let grow = 11.7e-6;
    let push = 1.5; // N in the last passes
    let rest = 2000.0; // N/mm, two bronze pads on the fork, its rail and the plate. Trial P21
    let mut flat = |a: f64| (2.0 * dice.roll() - 1.0) * a;
    let n = 100_000;
    let (mut seats, mut leads) = (Vec::with_capacity(n), Vec::with_capacity(n));
    for _ in 0..n {
        let gauge: f64 = (0..12).map(|_| flat(0.5)).sum::<f64>() * g("gauge_mm") / 2.0;
        seats.push(
            (gauge
                + flat(g("gauge_mm"))
                + flat(g("fine_mm") / 2.0)
                + flat(g("warm_K")) * grow * 10.0
                + flat(0.3) * 2.0 * push / rest)
                .abs(),
        );
        // 300 mm of a thread with a lead of 10: scale, angle at both ends, bar longer or shorter than the bed
        let turn = (flat(g("angle_deg")) - flat(g("angle_deg"))) / 360.0 * 10.0;
        leads.push((flat(g("scale_mm")) + turn + flat(g("warm_K")) * grow * 300.0).abs());
    }
    let at = |v: &mut Vec<f64>| {
        v.sort_by(f64::total_cmp);
        v[n * 999 / 1000] * 1000.0
    };
    vec![
        most("turning.seat", "Error of a ground diameter, 999 of 1000", round(at(&mut seats), 1), "um", 4.5)
            .basis("gauge, master, last pass, warmth and rest, 100,000 draws. Half of h6 on 8 and 10 mm")
            .note("The gauge touches the bar beside the wheel, so wear of the wheel does not count"),
        most("turning.lead", "Error of the lead on 300 mm, 999 of 1000", round(at(&mut leads), 1), "um", 50.0)
            .basis("glass scale, angle of the work and 3 K between bar and bed. Limit: class C7 of ISO 3408, as the rolled screws of today")
            .note("The ground screws C5 of today keep 23 um"),
    ]
}

// --- drives

fn drives(c: &Cell, d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let cut = g("press_steel") * g("cut_steel_mm") * g("feed_mm");
    let turn = cut * 0.013;
    let drill = g("press_steel") * g("feed_mm") * g("drill_mm").powi(2) / 8.0 / 1000.0;
    let work = turn.max(drill);
    let low = margins(c, d, &|a| match a.name.as_str() {
        "Z" => (cut * 0.5 + g("press_steel") * g("feed_mm") / 2.0 * g("drill_mm") * 0.5, 0.0, None),
        "X" => (cut * 0.6, 1.0, None),
        "Tail" => (60.0, 0.0, None),
        "Rest" => (12.0, 0.0, None),
        "B" => (0.4, 0.7, None),
        "Turret" => (0.0, 0.0, None),
        _ => (0.0, 1.0, None),
    });
    let own = d.rows("Motors/data/motors.csv");
    let curve = |m: &str, rpm: f64| {
        let r = own.iter().find(|r| &r["motor"] == m);
        let v: Vec<(f64, f64)> = r.map_or(vec![], |r| {
            r["curve_unlucky"]
                .split_whitespace()
                .filter_map(|q| q.split_once(':'))
                .map(|(a, b)| (num(a), num(b)))
                .collect()
        });
        v.windows(2)
            .find(|w| rpm <= w[1].0)
            .map_or(f64::NAN, |w| w[0].1 + (w[1].1 - w[0].1) * (rpm - w[0].0) / (w[1].0 - w[0].0))
    };
    let ratio = c.axes.iter().find(|a| a.name == "C").map_or(f64::NAN, |a| a.row.f("gear"));
    let rpm = g("speed_steel") / PI / 0.026 * ratio;
    let has = curve("M60F", rpm) * ratio * 0.9;
    vec![
        least(
            "turning.axes",
            "Torque of an unlucky own motor over the hardest move of each axis",
            low.value(),
            "x",
            1.3,
        )
        .worst(low.at)
        .basis("forces of turning and drilling steel, curves of design/Motors/data/motors.csv"),
        least("turning.torque", "Torque at the work over the hardest cut", round(has / work, 2), "x", 1.3)
            .worst(format!(
                "{has:.2} Nm against {turn:.2} Nm of turning and {drill:.2} Nm of an {:.0} mm drill",
                g("drill_mm")
            ))
            .basis("own motor M60F at the speed of a 26 mm bar, belt 4:1"),
    ]
}

// --- safety

/// Energy in J that a sheet stops. Formula of the Stanford Research Institute for steel sheets, here with the strength of the sheet.
fn stops(thick_mm: f64, strength_mpa: f64, wide_mm: f64) -> f64 {
    let (t, u, w) = (thick_mm / 25.4, strength_mpa * 145.04, wide_mm / 25.4);
    w * u / 46_500.0 * (16_000.0 * t * t + 1_500.0 * t) * 1.356
}

fn safety(c: &Cell, d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let r = g("wheel_mm") / 2000.0;
    let kg = PI * r * r * 0.01 * 2200.0;
    // the worst: a third of the wheel flies off with all of its energy, at 1.2 times the speed
    let energy = kg / 3.0 * (g("wheel_ms") * 1.2).powi(2) / 2.0;
    let mut low = Worst::least();
    for (name, i, mpa) in
        [("Housing front", 1, 190.0), ("Housing roof", 2, 190.0), ("Housing back", 1, 190.0), ("Hatch", 1, 60.0)]
    {
        low.see(
            stops(c.thick(name, i), mpa, r * 1000.0) / energy,
            format!("{name}, {:.1} mm against {energy:.0} J", c.thick(name, i)),
        );
    }
    let tray = c.bounds("Tray");
    let litres = (0..3).map(|i| tray.1[i] - tray.0[i] - 4.0).product::<f64>() * 1e-6;
    let (thread, way) = grinding(d);
    let power = thread.max(way) / 0.5 + 60.0 + 25.0 * pumps(d, "") + 90.0 + 6.0 * 12.0;
    vec![
        least("turning.burst", "Energy that the housing stops over that of a third of a burst wheel", low.value().map(|v| round(v, 1)), "x", 2.0)
            .worst(low.at)
            .basis("sheet formula of the Stanford Research Institute, made for steel, with the strength of aluminium and polycarbonate")
            .note("No proof for a guard after ISO 16089. A person skilled in guards has to check it before the first run"),
        least("turning.tray", "Room in the tray over the coolant of the cell", round(litres / g("coolant_l"), 1), "x", 1.1)
            .worst(format!("{litres:.0} l"))
            .basis("the motor cell stands below, nothing may drip on it"),
        most("turning.power", "Power that the cell draws at most", round(power, 0), "W", 2944.0)
            .worst("wheel, work, pumps, fan, control, axes")
            .basis("16 A at 230 V, used to 80 %"),
    ]
}

// --- time and price

/// Minutes and mm3 of steel for a row of the work list, worked out again.
fn minutes(d: &Design, kind: &str, text: &str, long: f64) -> (f64, f64) {
    let g = |n: &str| p(d, n);
    let dress = |mm3: f64| (mm3 / g("dress_mm3")).ceil() * g("dress_s");
    let back = |mm: f64| mm / 1000.0 / g("rapid_ms") + g("turn_round_s");
    if kind == "ways" {
        let way = long - 16.0;
        let rounds = (g("way_left_mm") / g("way_ae_mm")).ceil() + g("spark");
        let mm3 = 2.0 * way * g("way_left_mm") * WAY;
        return ((2.0 * rounds * (way / 1000.0 / g("way_ms") + back(way)) + dress(mm3)) / 60.0, mm3);
    }
    let (dia, lead, starts) = size(text);
    let long = if kind == "unit" { long } else { (long - 35.0).max(10.0) };
    let rib = g(if lead < 3.0 { "rib_fine_mm" } else { "rib_mm" });
    let deep = deep(d);
    let rounds = ((deep - g("left_mm")) / g("ae_mm")).ceil() + (g("left_mm") / g("ae_last_mm")).ceil() + g("spark");
    let each = long / lead * PI * dia / 1000.0 / g("work_ms") + back(long);
    let mid = PI * (dia - deep);
    let track = (mid * mid + lead * lead).sqrt() * long / lead * starts;
    let seats = 43.0 * PI * (dia - 1.0);
    let mm3 = track * deep * (rib + deep * 15f64.to_radians().tan()) + seats;
    ((rounds * starts * each + seats / (g("ae_mm") * g("work_ms") * 1000.0 * rib) + dress(mm3)) / 60.0, mm3)
}

fn work(d: &Design) -> Vec<Finding> {
    let list = d.rows("Lathe/data/work.csv");
    let bill = d.rows("Linear/data/bill.csv");
    let g = |n: &str| p(d, n);
    let (mut own, mut told, mut mm3) = (0.0, 0.0, 0.0);
    let mut missing = 0;
    for r in bill.iter() {
        let name = format!("{} {}", &r["axis"], &r["item"]);
        for kind in if &r["kind"] == "unit" { vec!["screw", "ways"] } else { vec!["screw"] } {
            let as_ = if kind == "ways" { "ways" } else { &r["kind"] };
            let (m, v) = minutes(d, as_, &r["size"], r.f("long_mm"));
            own += m;
            mm3 += v;
            match list.iter().find(|q| &q["work"] == kind && q["what"] == name) {
                Some(q) => told += q.f("cell_min") * q.f("pieces"),
                None => missing += 1,
            }
        }
    }
    let turned: f64 = list.iter().filter(|q| &q["work"] == "turned").map(|q| q.f("cell_min") * q.f("pieces")).sum();
    let days = (own + turned) / 60.0 / g("ready") / 24.0;
    let line = d
        .rows("Lathe/data/saving.csv")
        .iter()
        .find(|r| r["case"].starts_with("lathe"))
        .map_or(f64::NAN, |r| r.f("days_p95"));
    // wheel: wear by the steel, and what the diamond takes
    let round_ = PI * (g("wheel_mm") + g("wheel_worn_mm")) / 2.0;
    let large = mm3 / g("wear_ratio") / (round_ * g("rib_mm")) + mm3 / g("dress_mm3") * g("dress_mm");
    let wheels = large / ((g("wheel_mm") - g("wheel_worn_mm")) / 2.0);
    let bought =
        d.rows("Lathe/inputs/more.csv").iter().find(|r| &r["item"] == "large wheels").map_or(0.0, |r| r.f("pieces"));
    vec![
        most(
            "turning.list",
            "Difference between the work list and the same work counted again",
            round(100.0 * (told / own - 1.0).abs() + 100.0 * missing as f64, 2),
            "%",
            1.0,
        )
        .worst(format!("{:.0} h for threads, seats and ways, {missing} missing", own / 60.0))
        .basis("Lathe/data/work.csv against passes, speeds and dressing of inputs/process.csv"),
        most("turning.time", "Days that the cell works for one line", round(days, 1), "days", line)
            .worst(format!(
                "{:.0} h of grinding, {:.0} h of turning, ready {:.0} % of the time",
                own / 60.0,
                turned / 60.0,
                100.0 * g("ready")
            ))
            .basis("limit: days in which a line is built, 19 times of 20, data/saving.csv"),
        most(
            "turning.wheels",
            "Large grinding wheels that one line wears, over those that are paid for",
            round(wheels / bought, 2),
            "x",
            1.0,
        )
        .worst(format!("{wheels:.1} wheels, {:.0} cm3 of steel", mm3 / 1000.0))
        .basis("40 mm3 of steel for one of wheel, and 0.03 mm for each dressing"),
    ]
}

/// Price of the cell in US$, of the bought units and screws that fall away, and of the material for our own. All with
/// freight, duty and spares of 10.5 % and the reserve of 20 %, as for the line.
pub fn cost(d: &Design) -> [f64; 3] {
    let more = d.rows("Lathe/inputs/more.csv");
    let lines = d.rows("data/cost_lines.csv");
    let listed = |n: &str| lines.iter().find(|l| &l["name"] == n).unwrap_or_else(|| panic!("no price of {n}"));
    let (metal, shops) = super::cost::blanks(d, "Lathe");
    let (mut parts, mut steps) = (metal + shops, 0.0);
    for r in d.rows("Lathe/data/parts.csv").iter().filter(|r| &r["make"] == "buy") {
        parts += r.f("usd").max(0.0);
    }
    for a in d.rows("Lathe/data/axes.csv").iter() {
        steps += (!a["motor"].starts_with("M60")) as u8 as f64;
    }
    let extra: f64 = more.iter().filter(|r| &r["how"] == "cell").map(|r| r.f("pieces") * r.f("usd")).sum();
    let whole = super::first_line::CELL;
    let cell = (parts + extra + (steps / 4.0_f64).ceil() * listed("CL57E-4A").f("each_USD")) * whole;
    let bill = first_bill(d);
    let sum = |n: &str| bill.iter().map(|r| r.f(n)).sum::<f64>() * whole;
    [cell, sum("bought_usd"), sum("material_usd")]
}

/// The own units and screws that the first line really uses: not those of machines that it is built without, and not those where a
/// bought lead screw is planned.
fn first_bill(d: &Design) -> Vec<Row> {
    let here = in_first_line(d);
    d.rows("Linear/data/bill.csv").iter().filter(|r| here(&r["axis"])).cloned().collect()
}

fn in_first_line(d: &Design) -> impl Fn(&str) -> bool {
    let (away, led) = (super::first_line::away(d), super::linear::led_by_lead_screws(d));
    move |axis| !away.contains(axis.split('/').next().unwrap_or("")) && !led.contains(axis)
}

fn price(d: &Design) -> Vec<Finding> {
    let [cell, bought, material] = cost(d);
    let whole = super::first_line::CELL;
    let lines = d.rows("data/cost_lines.csv");
    let listed = |n: &str| lines.iter().find(|l| &l["name"] == n).unwrap_or_else(|| panic!("no price of {n}"));
    let whole_bill = d.rows("Linear/data/bill.csv").len() as f64;
    let (bill, here) = (first_bill(d), in_first_line(d));
    let units = bill.iter().filter(|r| &r["kind"] == "unit").count() as f64;
    let screws = bill.len() as f64 - units;
    let g = |n: &str| p(d, n);
    let list = d.rows("Lathe/data/work.csv");
    let hours = (units * g("unit_people_min") + screws * g("nut_people_min") + units * g("unit_mill_min") * 0.15)
        / 60.0
        + (list.iter().filter(|r| ["screw", "ways"].contains(&&r["work"])))
            .filter(|r| here(r["what"].split(' ').next().unwrap_or("")))
            .map(|r| r.f("people_min"))
            .sum::<f64>()
            / 60.0;
    let pay = lines
        .iter()
        .find(|l| &l["what"] == "assembler" || &l["name"] == "assembler")
        .map_or(f64::NAN, |l| l.f("each_USD"));
    // turned parts that the first line needs and the cell cannot make. The used lathe would make them
    let away: f64 = list.iter().filter(|r| &r["work"] == "outside").map(|r| r.f("first_line")).sum();
    let outside = away * g("outside_usd") * whole;
    let cases = d.rows("Lathe/data/saving.csv");
    let paid = |n: &str| cases.iter().find(|r| r["case"].starts_with(n)).map_or(f64::NAN, |r| r.f("pay_usd"));
    let each = bought - material - hours * pay + paid("used") - paid("lathe") - outside;
    let lathe = listed("Used lathe").f("each_USD") + listed("Turning holders and inserts").f("each_USD");
    let used = d.rows("Linear/data/choice.csv").iter().filter(|r| &r["own"] == "yes").count() as f64;
    vec![
        least("turning.parts_price", "Bought units and screws that fall away in the first line over the price of the cell and of their material", round(bought / (cell + material), 2), "x", 1.0)
            .worst(format!("US${bought:.0} bought before, US${cell:.0} for the cell, US${material:.0} of material"))
            .basis("Linear/data/bill.csv and data/parts.csv, with freight and 20 % reserve")
            .note("Counts in the price of the parts of a line (finding F111). Work is in turning.saving"),
        least("turning.saving", "What the first line saves over the price of the cell, with all pay", round((each + lathe) / cell, 2), "x", 1.0)
            .worst(format!("US${each:.0} for each line after {hours:.0} h of people, US${lathe:.0} for the used lathe, {away:.0} parts from outside for US${outside:.0}, against US${cell:.0}"))
            .basis("pay for putting units together and grinding is taken off, and US$45 for each turned part that the cell cannot make, a guess"),
        most("turning.count", "Axes that are chosen but not in the bill, or the other way", (used - whole_bill).abs(), "axes", 0.0)
            .basis("Linear/data/choice.csv against Linear/data/bill.csv"),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn slow_and_fast_bands_follow_jaeger() {
        // fast and even heat: 1.128 q sqrt(long / v) / sqrt(k rho c), with a triangle about 1.06
        let (q, long, v) = (5e7, 1e-3_f64, 2.0);
        let book = 1.06 * q * (long / v).sqrt() / (K / ALPHA.sqrt());
        let mine = band(q, long, v, 0.0);
        assert!((mine / book - 1.0).abs() < 0.08, "{mine} against {book}");
        assert!(band(q, long, v, 1e-4) < mine);
    }

    #[test]
    fn an_hour_is_an_hour() {
        assert!((hour(200.0, 3600.0) - 200.0).abs() < 1e-9);
        assert!(hour(400.0, 0.001) < 220.0);
    }

    #[test]
    fn a_straight_groove_has_the_width_of_the_rib() {
        // hardly any lead: the wheel cuts its own shape
        let g = groove(10.0, 0.5, 0.1, 75.0, 1.4, 1.2, 0.8);
        let wide = 5.0 - g.land;
        assert!((wide - (1.4 + 1.6 * 15f64.to_radians().tan())).abs() < 0.03, "{wide}");
        assert!(g.root.abs() < 0.01 && (g.clear - 0.4).abs() < 0.02, "{} {}", g.root, g.clear);
    }

    #[test]
    fn one_vibration_gives_the_limit_of_tlusty() {
        // b = 2 k z (1 + z) / ks for a single mode in line with the force
        let (k, z, w) = (1e7f64, 0.03, 2.0 * PI * 200.0);
        let s = w / k.sqrt();
        let b = calm(&[[w, s, 0.0, 0.0]], z, 2e9, [1.0, 0.0, 0.0], [1.0, 0.0, 0.0], 0.0, 1.0);
        assert!((b / (2.0 * k * z * (1.0 + z) / 2e9) - 1.0).abs() < 0.02, "{b}");
    }
}
