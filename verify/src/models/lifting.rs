//! The tray lift of design/Lift: bodies and moves, how level the tray arrives, what holds it, what a person can reach, price.

use std::f64::consts::PI;

use super::beams::{ALUMINIUM, Grid, P3, STEEL, Section};
use super::motorcell::{Cell, margins, shapes, tell};
use crate::judge::{Finding, Worst, least, most, round};
use crate::table::{Design, Row};

const G: f64 = 9.81;

pub fn run(d: &Design) -> Vec<Finding> {
    look_at(d, 4)
}

/// Every fault on a line of its own.
pub fn every(d: &Design) -> bool {
    tell(&look_at(d, usize::MAX))
}

fn look_at(d: &Design, limit: usize) -> Vec<Finding> {
    let c = Cell::of(d, "Lift");
    let mut out = shapes(&c, d, "lifting", "tray lift", false, limit).0;
    out.extend(level(&c, d));
    out.extend(held(&c, d));
    out.extend(people(&c, d));
    out.extend(money(d));
    out.retain(|f| d.wants(&f.id));
    out
}

fn p(d: &Design, name: &str) -> f64 {
    d.rows("Lift/inputs/process.csv").iter().find(|r| &r["name"] == name).map_or(f64::NAN, |r| r.f("value"))
}

fn places(d: &Design) -> Vec<Row> {
    d.rows("Lift/inputs/places.csv").iter().cloned().collect()
}

/// Axis across the line of travel of the tray, 0 = x, 1 = y.
fn along(r: &Row) -> usize {
    if &r["side"] == "front" { 1 } else { 0 }
}

/// Sag of the platform at the end that looks to the cell, with the full tray, and the play of the shoes.
fn level(c: &Cell, d: &Design) -> Vec<Finding> {
    let (mut sag, mut lean, mut sway) = (Worst::most(), Worst::most(), Worst::least());
    let mut turns = 0.0f64; // of the screw in a second, the fastest
    for r in places(d) {
        let n = &r["place"];
        let (long, up) = (r.f("tray_long_mm") / 1000.0, r.f("tray_up_mm"));
        let (u, v) = (along(&r), 1 - along(&r));
        let (mast, top) = (c.bounds(&format!("{n} mast")), up / 1000.0);
        let tray = r.f("middle_mm") / 1000.0;
        // tube of the mast from the table of bodies: outside minus the hole
        let wide = (mast.1[u] - mast.0[u]) / 1000.0;
        let hole = d.rows("Lift/data/shapes.csv");
        let hole = hole.iter().find(|q| q["name"] == format!("{n} mast") && &q["what"] == "cut").unwrap();
        let hole = (hole.f("x1") - hole.f("x0")).min(hole.f("y1") - hole.f("y0")) / 1000.0;
        let tube = Section::tube(STEEL, wide, wide, (wide - hole) / 2.0);
        let across = (mast.0[v] + mast.1[v]) / 2000.0;
        let beam = c.bounds(&format!("{n} beam"));
        let arms: Vec<(P3, P3)> = (c.parts.iter())
            .filter(|q| q.name == format!("{n} arm") || q.name.starts_with(&format!("{n} arm ")))
            .map(|q| (q.lo, q.hi))
            .collect();
        let mid = |b: &(P3, P3), k: usize| (b.0[k] + b.1[k]) / 2000.0;
        let at = |a: f64, b: f64, z: f64| -> P3 { if u == 1 { [b, a, z] } else { [a, b, z] } };
        let (um, bv) = ((mast.0[u] + mast.1[u]) / 2000.0, mid(&beam, v));
        let low = c.bounds(&format!("{n} slide front")).0[2];
        let high = c.bounds(&format!("{n} slide front")).1[2];
        let lift = up - p(d, "low_mm");
        let (z0, z1) = ((low + 35.0 + lift) / 1000.0, (high - 35.0 + lift) / 1000.0);
        let end = mast.1[2] / 1000.0;
        let tie = end - 0.01; // the slide runs round the mast, so only the plate at its head can hold it: on the frame of the shaft
        let level = z1;
        // nodes: mast at foot, tie, lower and upper shoes, top; slide low and high; beam at its middle and at each arm; arm ends under the tray
        let mut nodes = vec![
            at(um, across, 0.01),
            at(um, across, tie),
            at(um, across, z0),
            at(um, across, z1),
            at(um, across, end),
        ];
        nodes.extend([at(um, across, z0), at(um, across, z1), at(um, bv, level)]);
        let first = nodes.len();
        for a in &arms {
            nodes.push(at(mid(a, u), bv, level));
            nodes.push(at(mid(a, u), tray, level));
        }
        let mut g = Grid::new(nodes.clone());
        let side = at(1.0, 0.0, 0.0);
        let mut order: Vec<usize> = (0..5).collect();
        order.sort_by(|a, b| nodes[*a][2].total_cmp(&nodes[*b][2]));
        order.windows(2).for_each(|w| g.beam(w[0], w[1], &tube, side));
        // foot plate of 10 mm on four anchors, and the tie, which holds across and not in height
        g.spring(None, 0, nodes[0], [2e7, 2e7, 5e7, 1.2e5, 1.2e5, 5e4]);
        g.spring(None, 1, nodes[1], [p(d, "tie_N_per_m"), p(d, "tie_N_per_m"), 0.0, 0.0, 0.0, 0.0]);
        for (m, s) in [(2, 5), (3, 6)] {
            g.spring(Some(m), s, nodes[m], [2e7, 2e7, 0.0, 0.0, 0.0, 2e4]); // POM shoes of 50 x 50 x 4 mm
        }
        let plates = Section::bar(ALUMINIUM, 0.12, 0.05);
        g.beam(5, 6, &plates, side);
        g.spring(Some(4), 5, nodes[5], [0.0, 0.0, 1.2e7, 0.0, 0.0, 0.0]); // threaded rod between nut and head, with its bearings, taken low
        g.rigid(6, 7);
        let bar = Section::tube(ALUMINIUM, 0.04, 0.04, 0.003);
        let mut line: Vec<usize> = std::iter::once(7).chain((0..arms.len()).map(|i| first + 2 * i)).collect();
        line.sort_by(|a, b| nodes[*a][u].total_cmp(&nodes[*b][u]));
        line.windows(2).for_each(|w| g.beam(w[0], w[1], &bar, [0.0, 0.0, 1.0]));
        let one = arms.iter().map(|a| (a.1[2] - a.0[2]) / 1000.0).fold(f64::INFINITY, f64::min);
        let arm = Section::tube(ALUMINIUM, 0.04, one, 0.003);
        let kg = r.f("most_kg") + c.load(n) * 0.5;
        for i in 0..arms.len() {
            let (a, b) = (first + 2 * i, first + 2 * i + 1);
            g.beam(a, b, &arm, [0.0, 0.0, 1.0]);
            g.mass(b, nodes[b], kg / arms.len() as f64, [0.05, 0.3, 0.05]);
        }
        let mut f = vec![0.0; g.size()];
        for i in 0..arms.len() {
            let b = first + 2 * i + 1;
            g.load(b, nodes[b], 2, -kg / arms.len() as f64 * G, &mut f);
        }
        let x = g.solve(&f);
        // the end towards the cell is the one with the smallest distance to the line
        let inner = if &r["side"] == "front" {
            (0..arms.len()).max_by(|a, b| nodes[first + 2 * a][u].total_cmp(&nodes[first + 2 * b][u])).unwrap()
        } else {
            (0..arms.len()).min_by(|a, b| nodes[first + 2 * a][u].total_cmp(&nodes[first + 2 * b][u])).unwrap()
        };
        let node = first + 2 * inner + 1;
        let wide = r.f("tray_wide_mm") / 2000.0;
        let drop = |s: f64| {
            let mut q = nodes[node];
            q[v] += s * wide;
            g.moves(node, q, &x)[2] * 1000.0
        };
        let (a, b) = (drop(-1.0), drop(1.0));
        // the empty lift is levelled to the strips of the cell. What the tray adds counts, half of it is set in advance
        let share = r.f("most_kg") / kg;
        let worst = a.min(b) * share / 2.0;
        let play = 2.0 * p(d, "shoe_play_mm") * (long / 2.0) / ((z1 - z0) + 0.05);
        sag.see(
            worst.abs() + play / 2.0,
            format!("{n}: sags {:.2} mm, play of the shoes {:.2} mm", (a.min(b) * share).abs(), play),
        );
        // lying across: the tray must not slide sideways off its strips
        lean.see(((a - b).abs() / (2.0 * wide * 1000.0)).atan().to_degrees(), n.to_string());
        sway.see(g.modes()[0].0 / 2.0 / PI, format!("{n}, tray at {top:.2} m"));
        let axis = c.axes.iter().find(|a| a.name == *n).unwrap();
        turns = turns.max(axis.row.f("speed") / axis.row.f("per_turn"));
    }
    vec![
        most(
            "lifting.level",
            "Step between the strips of the lift and those of the cell when the full tray arrives",
            sag.value().map(|v| round(v, 2)),
            "mm",
            p(d, "level_mm"),
        )
        .worst(sag.at)
        .basis("mast, slide, beam and arms as beams, half of the sag is set in advance"),
        most("lifting.lean", "Slope of the platform across the tray", lean.value().map(|v| round(v, 2)), "deg", 0.5)
            .worst(lean.at),
        least(
            "lifting.sway",
            "Slowest swinging of a lift with its tray at the top",
            sway.value().map(|v| round(v, 1)),
            "Hz",
            round(1.5 * turns, 1),
        )
        .worst(sway.at)
        .basis("1.5 times the turns of the screw in a second: a rod that is not straight shakes the lift that often"),
    ]
}

/// Load on the screw, N: tray, platform, and the shoes that rub because the load hangs beside the mast.
fn load(c: &Cell, d: &Design, r: &Row) -> (f64, f64) {
    let n = &r["place"];
    let v = 1 - along(r);
    let kg = c.load(n) + r.f("most_kg");
    let screw = c.bounds(&format!("{n} screw"));
    let slide = c.bounds(&format!("{n} slide front"));
    let out = ((screw.0[v] + screw.1[v]) / 2.0 - r.f("middle_mm")).abs() / 1000.0;
    let apart = (slide.1[2] - slide.0[2] - 70.0) / 1000.0;
    let press = kg * G * out / apart;
    (kg * G, 2.0 * press * p(d, "shoe_friction"))
}

fn held(c: &Cell, d: &Design) -> Vec<Finding> {
    let (big, pitch) = (p(d, "screw_mm"), p(d, "pitch_mm"));
    let mid = big - 0.6495 * pitch;
    let core = big - 1.2269 * pitch;
    let climb = pitch / PI / mid;
    let grip = |mu: f64| mu / 30f64.to_radians().cos();
    let (mut stays, mut press, mut whip, mut pull) = (Worst::most(), Worst::most(), Worst::least(), Worst::least());
    stays.see(climb.atan().to_degrees(), format!("M{big} x {pitch}"));
    let low = margins(c, d, &|a| {
        let r = places(d).into_iter().find(|r| r["place"] == a.name).unwrap();
        (load(c, d, &r).1, r.f("most_kg"), None)
    });
    for r in places(d) {
        let n = &r["place"];
        let (weight, rub) = load(c, d, &r);
        let nut = c.bounds(&format!("{n} nut"));
        let high = nut.1[2] - nut.0[2];
        let area = PI * mid * 0.5413 * pitch * high / pitch;
        press.see((weight + rub) / area, format!("{n}, {:.0} N", weight + rub));
        let screw = c.bounds(&format!("{n} screw"));
        let free = (screw.1[2] - screw.0[2]) / 1000.0;
        let axis = c.axes.iter().find(|a| a.name == *n).unwrap();
        let rpm = axis.row.f("speed") / axis.row.f("per_turn") * 60.0;
        // bar held in a bearing pair at the top and guided in the coupling: 15.4 = (4.73 + 3.93) / 2 squared, between both cases
        let i = PI / 64.0 * (core / 1000.0).powi(4);
        let kg = PI / 4.0 * (core / 1000.0).powi(2) * 7850.0;
        let own = 15.4 / free.powi(2) * (210e9 * i / kg).sqrt() / 2.0 / PI * 60.0;
        whip.see(own / rpm, format!("{n}, {free:.2} m, {rpm:.0} turns a minute"));
        // the tray stays also if the nut wears through and the catch nut takes it with a drop of 4 mm
        let catch = c.bounds(&format!("{n} catch nut"));
        let shear = PI * core * (catch.1[2] - catch.0[2]) * 0.75 * 100.0; // N, soft steel at 100 MPa in shear
        pull.see(
            shear / (4.0 * (weight + rub)),
            format!("{n}, dropped by 4 mm on it: counted as four times the weight"),
        );
    }
    let mut keep = Worst::least();
    // without current: friction at its lowest against the climb, and the brake of the motor on top
    keep.see(grip(p(d, "friction_low")) / climb, "friction at its lowest, without the brake");
    vec![
        least(
            "lifting.torque",
            "Torque of an unlucky own motor over the full tray and the rubbing shoes",
            low.value().map(|v| round(v, 2)),
            "x",
            1.5,
        )
        .worst(low.at)
        .basis("the load hangs beside the mast, so four shoes press on it"),
        least(
            "lifting.stays",
            "Friction in the thread over what it takes to run down by itself",
            keep.value().map(|v| round(v, 2)),
            "x",
            2.0,
        )
        .worst(keep.at)
        .basis("the motor has a brake as well"),
        most("lifting.climb", "Angle of the thread", stays.value().map(|v| round(v, 2)), "deg", p(d, "hold_angle_deg"))
            .worst(stays.at)
            .basis("BIA study 6035 on vehicle lifts: up to about 2.4 degrees a screw holds itself safely"),
        most(
            "lifting.nut",
            "Pressure on the thread of the bronze nut",
            press.value().map(|v| round(v, 2)),
            "MPa",
            p(d, "bronze_MPa"),
        )
        .worst(press.at),
        least(
            "lifting.whip",
            "Speed at which the long screw starts to whip over its speed",
            whip.value().map(|v| round(v, 1)),
            "x",
            1.5,
        )
        .worst(whip.at),
        least(
            "lifting.catch",
            "Strength of the catch nut over the tray that drops on it",
            pull.value().map(|v| round(v, 1)),
            "x",
            3.0,
        )
        .worst(pull.at),
    ]
}

/// What a person can reach and has to lift, and whether the shaft stands when somebody leans on it.
fn people(c: &Cell, d: &Design) -> Vec<Finding> {
    let (mut far, mut kg, mut stand) = (Worst::least(), Worst::most(), Worst::least());
    for r in places(d) {
        let n = &r["place"];
        let (u, v) = (along(&r), 1 - along(&r));
        let door = c.bounds(&format!("{n} door"));
        // from the upper edge of the door to the lower edge of the opening into the cell, straight through the shaft
        let up = r.f("tray_up_mm") - 14.0 - door.1[2];
        let wall = c.bounds(&format!("{n} wall left"));
        let across = wall.1[u] - wall.0[u];
        far.see(up.max(0.0).hypot(across) / p(d, "arm_reach_mm"), n.to_string());
        kg.see(r.f("most_kg") / p(d, "hand_kg"), format!("{n}, {:.0} kg", r.f("most_kg")));
        // a person leans on the narrow side at 1.1 m. Four posts with their anchors and the mast hold
        let roof = c.bounds(&format!("{n} roof"));
        let deep = roof.1[v] - roof.0[v];
        let own: f64 = c.parts.iter().filter(|q| q.name.starts_with(n)).map(|q| q.kg).sum();
        let holds = own * G * deep / 2.0 + 4000.0 * deep * 0.8; // one anchor M10 in tension on each side, 4 kN
        stand.see(holds / (p(d, "lean_N") * 1100.0), n.to_string());
    }
    vec![
        least(
            "lifting.reach_in",
            "Way from the door to the opening of the cell over the reach of an arm",
            far.value().map(|v| round(v, 2)),
            "x",
            1.15,
        )
        .worst(far.at)
        .basis("ISO 13857. The door opens only when the lift stands at the bottom"),
        most(
            "lifting.hand",
            "Weight of a full tray over the guide value for a woman at waist height",
            kg.value().map(|v| round(v, 2)),
            "x",
            1.0,
        )
        .worst(kg.at)
        .basis("16 kg close to the body, HSE. The long tray wants two hands and a table of the same height"),
        least(
            "lifting.stand",
            "What holds the shaft upright over a person who leans on it",
            stand.value().map(|v| round(v, 1)),
            "x",
            2.0,
        )
        .worst(stand.at),
    ]
}

/// What one lift costs, with its own parts at the price of their material.
pub fn price(d: &Design, place: &str) -> f64 {
    let bought: f64 = (d.rows("Lift/data/parts.csv").iter())
        .filter(|r| r["name"].starts_with(place) && !r["usd"].is_empty())
        .map(|r| r.f("usd"))
        .sum();
    let more = d.rows("Lift/inputs/more.csv");
    let each = |item: &str| more.iter().find(|r| &r["item"] == item).map_or(f64::NAN, |r| r.f("usd"));
    let made: f64 = (d.rows("Lift/data/parts.csv").iter())
        .filter(|r| r["name"].starts_with(place) && r["usd"].is_empty())
        .map(|r| {
            let waste = if &r["make"] == "mill" { 1.6 } else { 1.12 };
            r.f("kg") * waste * each(&r["material"])
        })
        .sum();
    let parts: f64 = more.iter().filter(|r| &r["how"] != "kg").map(|r| r.f("usd") * r.f("pieces")).sum();
    bought + made + parts
}

fn money(d: &Design) -> Vec<Finding> {
    let mut all = Worst::most();
    for r in places(d) {
        all.see(price(d, &r["place"]), r["place"].to_string());
    }
    let trip = places(d).iter().map(|r| r.f("tray_up_mm") - p(d, "low_mm")).fold(0.0, f64::max);
    let speed = d.rows("Lift/data/axes.csv").iter().map(|r| r.f("speed")).fold(f64::INFINITY, f64::min);
    vec![
        most(
            "lifting.price",
            "Parts and material of the dearest lift",
            all.value().map(|v| round(v, 0)),
            "USD",
            p(d, "set_aside_usd"),
        )
        .worst(all.at)
        .basis("own parts at the price of their material. The price of the axis cell counts this"),
        most("lifting.trip", "Minutes for one trip up", round(trip / speed / 60.0, 1), "min", 3.0)
            .basis(format!("{:.0} trays a day", p(d, "trips_a_day"))),
    ]
}
