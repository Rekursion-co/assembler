//! The axis cell of design/Axis: bodies and moves, screws, pushing parts together, how straight a rail gets, a virtual run-in
//! with good and bad axes, the count of the work that it takes from people, time and price.

use std::collections::{BTreeMap, BTreeSet};
use std::f64::consts::PI;

use super::beams::{ALUMINIUM, Grid, P3, Section};
use super::motorcell::{Cell, margins, shapes, tell, timing};
use crate::judge::{Finding, Worst, least, most, round};
use crate::physics::values::Dice;
use crate::table::{Design, Row, num};

/// Lines until a cell has paid for itself that saves nothing.
const NEVER: f64 = 999.0;

pub fn run(d: &Design) -> Vec<Finding> {
    look_at(d, 4)
}

/// Every fault on a line of its own.
pub fn every(d: &Design) -> bool {
    tell(&look_at(d, usize::MAX))
}

fn look_at(d: &Design, limit: usize) -> Vec<Finding> {
    let c = Cell::of(d, "Axis");
    let mut out = shapes(&c, d, "fitting", "axis cell", false, limit).0;
    // a reader who looks at one result does not wait for the others
    let wants = |some: &[&str]| some.iter().any(|n| d.wants(&format!("fitting.{n}")));
    if wants(&["weight", "feet", "step"]) {
        out.extend(stand(&c, d));
    }
    if wants(&["driver", "torque", "bad_screws", "aim", "wedge", "press", "axes"]) {
        out.extend(screwing(&c, d));
    }
    if wants(&["grip", "closed", "straight", "bent", "sway", "again", "bad_axes"]) {
        out.extend(putting(&c, d));
    }
    if wants(&["pace", "count", "share", "time", "parts_price", "saving"]) {
        out.extend(work(&c, d));
    }
    out.retain(|f| d.wants(&f.id));
    out
}

fn p(d: &Design, name: &str) -> f64 {
    d.rows("Axis/inputs/process.csv").iter().find(|r| &r["name"] == name).map_or(f64::NAN, |r| r.f("value"))
}

fn sorted(mut v: Vec<f64>) -> Vec<f64> {
    v.sort_by(f64::total_cmp);
    v
}

// --- where it stands

fn stand(c: &Cell, d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let own: f64 = c.parts.iter().map(|q| q.kg).sum();
    let told: f64 = d.rows("Axis/data/on_shelf.csv").iter().map(|r| r.f("kg")).sum();
    let feet: Vec<P3> = c.parts.iter().filter(|q| q.name.starts_with("Foot")).map(|q| c.middle(&q.name)).collect();
    let n = feet.len() as f64;
    let mean: P3 = std::array::from_fn(|i| feet.iter().map(|f| f[i]).sum::<f64>() / n);
    let table = c.middle("Table")[0];
    let x = c.axes.iter().find(|a| a.name == "X").map(|a| &a.row).expect("no axis X");
    let porch = c.bounds("Porch strip").0[1];
    let mut low = Worst::least();
    // the table at both ends with two full trays, and at the lift while a full tray lies half on the porch
    for (what, move_, out) in [
        ("table at its left end", x.f("low"), false),
        ("at its right end", x.f("high"), false),
        ("tray half out", 0.0, true),
    ] {
        let places = [-1.0, 1.0].map(|s| table + s * 155.0 + move_);
        let mut all: Vec<(f64, f64, f64)> = c
            .parts
            .iter()
            .filter(|q| q.name != "Tray")
            .map(|q| {
                let with = q.group == "X";
                let mid = |i: usize| (q.lo[i] + q.hi[i]) / 2.0;
                (q.kg, mid(0) + if with { move_ } else { 0.0 }, mid(1))
            })
            .collect();
        all.push((g("tray_kg"), places[0], 425.0));
        // half of the tray that goes out is carried by the lift
        all.push(if out { (g("tray_kg") / 2.0, places[1], porch) } else { (g("tray_kg"), places[1], 425.0) });
        // the hook pushes with the friction of the tray, 430 mm above the feet
        let kg: f64 = all.iter().map(|a| a.0).sum();
        let mut mid = [0, 1].map(|i| all.iter().map(|a| a.0 * [a.1, a.2][i]).sum::<f64>() / kg);
        if out {
            mid[1] -= g("tray_kg") * g("tray_friction") * 430.0 / kg;
        }
        for f in &feet {
            let turn = |i: usize| {
                (mid[i] - mean[i]) * (f[i] - mean[i]) / feet.iter().map(|q| (q[i] - mean[i]).powi(2)).sum::<f64>()
            };
            low.see(kg * 9.81 * (1.0 / n + turn(0) + turn(1)), format!("foot at x {:.0}, y {:.0}, {what}", f[0], f[1]));
        }
    }
    let step = g("step_lift_mm") + g("step_sag_mm") + g("step_feet_mm");
    let tray = c.parts.iter().find(|q| q.name == "Tray").map_or(0.0, |q| q.kg);
    vec![
        most(
            "fitting.weight",
            "The cell with two full trays on the frame",
            round((own - tray + 2.0 * g("tray_kg")).max(told), 0),
            "kg",
            g("frame_kg"),
        )
        .worst(format!("{own:.0} kg of its own, {told:.0} kg in the table of its feet"))
        .basis("data/parts.csv and on_shelf.csv. It stands on the tunnel of the board loader, over two of its steel bearers"),
        least("fitting.feet", "Load on the foot that carries least", low.value().map(|v| round(v, 0)), "N", 50.0)
            .worst(low.at)
            .basis("masses of data/parts.csv, table at both ends, and a full tray half on its way to the lift"),
        least("fitting.step", "Chamfer of a tray over the step between lift and cell", round(g("tray_edge_mm") / step, 2), "x", 1.3)
            .worst(format!("{step:.1} mm if every error points the same way"))
            .basis("height of the lift, its sag under a full tray, height of the feet"),
    ]
}

// --- screws

fn curve(d: &Design, motor: &str) -> f64 {
    let own = d.rows("Motors/data/motors.csv");
    let text = own.iter().find(|r| &r["motor"] == motor).map_or(String::new(), |r| r["curve_unlucky"].to_string());
    text.split_whitespace().next().and_then(|q| q.split_once(':')).map_or(f64::NAN, |q| num(q.1))
}

/// Screws among 1,000 that do not find their hole, and the same for the lying driver that has to trust the nests.
fn aim(d: &Design, dice: &mut Dice) -> [f64; 2] {
    let g = |n: &str| p(d, n);
    let hang = g("wobble_deg").to_radians() * g("screw_mm");
    [false, true].map(|lying| {
        let n = 60_000;
        let missed = (0..n)
            .filter(|_| {
                let flat = |dice: &mut Dice, a: f64| (2.0 * dice.roll() - 1.0) * a;
                // what stays the same at every try
                let same: [f64; 2] = std::array::from_fn(|_| {
                    let place = if lying { flat(dice, g("nest_mm")) + flat(dice, g("bore_mm")) } else { 0.0 };
                    let seen = if lying { 0.0 } else { g("look_mm") * dice.normal() };
                    place + seen + flat(dice, g("runout_mm"))
                });
                (0..=g("retry") as usize).all(|i| {
                    let turn = i as f64 * 2.4;
                    let by = if i == 0 { 0.0 } else { g("beside_mm") };
                    let at: [f64; 2] = std::array::from_fn(|w| {
                        let aside = by * if w == 0 { turn.cos() } else { turn.sin() };
                        same[w] + aside + g("path_mm") * dice.normal() + hang * dice.normal()
                    });
                    at[0].hypot(at[1]) > g("catch_mm")
                })
            })
            .count();
        1000.0 * missed as f64 / n as f64
    })
}

/// Share of good screws that are reported, and of bad ones that are not.
fn heads(d: &Design, dice: &mut Dice) -> (f64, f64) {
    let g = |n: &str| p(d, n);
    let n = 100_000;
    let (mut wrong, mut missed) = (0, 0);
    for _ in 0..n {
        let noise = g("height_mm") * dice.normal();
        wrong += usize::from(noise.abs() > g("height_limit_mm"));
        let seen = if dice.roll() < g("bad_thread") {
            // the torque that is asked for never comes
            dice.between(0.1, g("strip_share")) * (1.0 + g("ring_gain") * dice.normal()) < 1.0
        } else {
            (dice.between(g("high_low_mm"), g("high_most_mm")) + noise).abs() > g("height_limit_mm")
        };
        missed += usize::from(!seen);
    }
    (wrong as f64 / n as f64, missed as f64 / n as f64)
}

/// Height of the tips of the jaws below the rail that carries them, m.
fn lever(c: &Cell) -> f64 {
    (c.middle("Jaw rail")[2] - c.bounds("Jaw").0[2] - 3.0) / 1000.0
}

fn screwing(c: &Cell, d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let mut dice = Dice::new(5);
    let mut strong = Worst::least();
    for (n, name) in [("Upright turn", "upright driver"), ("Side turn", "lying driver")] {
        let a = c.axes.iter().find(|a| a.name == n).expect("no driver");
        let has = curve(d, &a.row["motor"]) * 360.0 / a.row.f("per_turn") * a.row.f("eff");
        strong.see(has / g("most_Nm"), format!("{name}: {has:.1} Nm at its end"));
        strong.see(g("gear_Nm") / g("most_Nm"), "bought gear".to_string());
    }
    // the smallest torque suffers most from the zero of the ring
    let v = sorted(
        (0..60_000)
            .map(|_| {
                let x = 1.0 + g("ring_gain") * dice.normal() + g("ring_zero_Nm") / g("least_Nm") * dice.normal();
                x * (1.0 + g("bit_Nm") * dice.normal()) * (1.0 - g("settle_x") * dice.normal().abs())
            })
            .collect(),
    );
    let missed = aim(d, &mut dice);
    let bad = heads(d, &mut dice);
    // a part jams if it is tilted by more than play / diameter / friction
    let may = g("clear_um") / g("fit_mm") / g("wedge_mu");
    let tilt = sorted(
        (0..60_000)
            .map(|_| {
                let nest = (2.0 * dice.roll() - 1.0) * g("nest_tilt_mm") / 40.0 * 1000.0;
                (nest + g("jaw_tilt_mrad") * dice.normal()).abs()
                    + g("push_N") * lever(c).powi(2) / 2.0 / spring::TILT12C / lever(c) * 1000.0
            })
            .collect(),
    );
    let tilt = tilt[tilt.len() * 999 / 1000];
    let press = g("press_N") * lever(c) / 2.0;
    let low = margins(c, d, &|a| match a.name.as_str() {
        "X" => (0.0, 2.0 * g("tray_kg"), None),
        "Y" => (g("press_N"), 0.0, None),
        "Gripper" => (5.0, 0.5, None),
        "Grip" => (2.0 * g("grip_N"), 0.0, None), // one motor for both jaws
        "Upright" | "Side" => (g("set_down_N"), 0.0, None),
        "Upright turn" | "Side turn" => (0.3, 0.0, None),
        "Pull" => (g("tray_kg") * 9.81 * g("tray_friction"), g("tray_kg"), None),
        "Shutter" => (4.0, 0.0, None),
        _ => (0.0, 0.0, None),
    });
    vec![
        least(
            "fitting.driver",
            "Torque of the drivers over the largest torque that a screw gets",
            strong.value().map(|v| round(v, 2)),
            "x",
            1.2,
        )
        .worst(strong.at)
        .basis("unlucky own motor M42 at the end of a screw, gear 10:1, limit of the maker of the gear")
        .note("M5 is not turned by the cell"),
        least(
            "fitting.torque",
            "Torque that stays in a small screw over the asked one, 99 of 100",
            round(v[600], 3),
            "x",
            g("torque_least"),
        )
        .basis("error of the ring, friction behind it and what the joint loses, 60,000 draws with 0.3 Nm"),
        most(
            "fitting.aim",
            "Screws among 1,000 that do not find their hole in three tries",
            round(missed[0].max(missed[1]), 2),
            "per 1,000",
            2.0,
        )
        .worst(format!("upright {:.2}, lying {:.2}", missed[0], missed[1]))
        .basis("camera, nests, holes, bit and a screw that hangs askew, 60,000 draws"),
        most("fitting.bad_screws", "Bad screws that the cell does not notice", round(100.0 * bad.1, 2), "%", 3.0)
            .worst(format!("{:.3} % of the good ones are reported", 100.0 * bad.0))
            .basis("torque that does not come, or a head that stands too high, 100,000 draws")
            .note("A screw that is 2 mm too short is not seen"),
        least(
            "fitting.wedge",
            "Tilt at which a part jams on its shaft over its tilt, 999 of 1,000",
            round(may / tilt, 2),
            "x",
            1.5,
        )
        .worst(format!("{tilt:.1} of {may:.1} mrad"))
        .basis("play over diameter and friction, height of the nests, part between the jaws"),
        least(
            "fitting.press",
            "Moment that a rail block of the jaws carries over the one while bearings are pressed in",
            round(g("block_Nm") / press, 2),
            "x",
            2.0,
        )
        .worst(format!("{press:.1} Nm on each block"))
        .basis("catalogue value of MGN12C, static"),
        least(
            "fitting.axes",
            "Torque of an unlucky own motor over the hardest move of each axis",
            low.value(),
            "x",
            1.3,
        )
        .worst(low.at)
        .basis("masses of data/parts.csv with two trays of 15 kg, curves of design/Motors/data/motors.csv"),
    ]
}

// --- stiffness

mod spring {
    pub const RAIL15: f64 = 130e6; // as in turning.rs
    pub const MGN12C: f64 = 30e6; // small block with light preload. Makers give few numbers, taken low
    pub const TILT12C: f64 = 1.5e3; // Nm for one radian, from the same block
    pub const DRIVE_X: f64 = 14e6; // ball nut 1210, its bearing and the screw
    pub const DRIVE_Y: f64 = 20e6; // the same for 1204
    pub const DRIVE_Z: f64 = 7e6; // own screw 8 x 2 with a cast nut
    pub const DRIVE_JAW: f64 = 5e6;
    pub const TRAY: f64 = 3e6; // tray between the guide and its leaf spring
    pub const NEST: f64 = 3e6; // plastic nest screwed to the tray
    pub const FOOT: f64 = 0.14e6; // rubber buffer 30 x 20 mm of 55 Shore: 3 MPa, a little stiffer because it is flat. Sideways a quarter
}

/// Stand, portal, carriage and gripper on one side, table, tray and nest on the other. Both ends stand at the same point of a rail.
struct Frame {
    grid: Grid,
    jaw: usize,
    rail: usize,
}

fn frame(c: &Cell, soft: f64) -> Frame {
    let m = |v: P3| v.map(|x| x / 1000.0);
    let k = |x: f64, y: f64, z: f64| [x * soft, y * soft, z * soft, 0.0, 0.0, 0.0];
    let mid = |n: &str| c.middle(n);
    let mut at: Vec<P3> = vec![];
    let mut node = |p: P3| {
        at.push(m(p));
        at.len() - 1
    };
    let down = c.bounds("Jaw").0[2] - 2461.0; // the jaws go down to the rail
    let tube = mid("Bed tube west south")[2];
    let (xs, xl, xr) = (mid("Sill")[0], mid("Foot")[0], mid("Foot 2")[0]);
    let ys = [mid("Foot")[1], mid("Foot 3")[1]];
    let feet = ["Foot", "Foot 2", "Foot 3", "Foot 4"].map(&mid);
    let beam = mid("Beam");
    let (px, py) = (mid("Portal leg south")[1], mid("Portal leg north")[1]);
    let table = mid("Table");
    let jaw = [(mid("Jaw")[0] + mid("Jaw 2")[0]) / 2.0, mid("Jaw")[1], 2464.0];
    let foot: Vec<usize> = feet.iter().map(|f| node([f[0], f[1], 2005.0])).collect();
    let knee: Vec<usize> = feet.iter().map(|f| node([f[0], f[1], mid("Leg brace")[2]])).collect();
    // each bed tube: end, leg, sill, middle, leg, end beam
    let bed: Vec<Vec<usize>> = ys
        .iter()
        .map(|y| [410.0, xl, xs, (xs + xr) / 2.0, xr, mid("End beam")[0]].map(|x| node([x, *y, tube])).to_vec())
        .collect();
    let sill = [node([xs, px, tube]), node([xs, py, tube])];
    let top = [node([xs, px, beam[2]]), node([xs, jaw[1], beam[2]]), node([xs, py, beam[2]])];
    let car = node(mid("Carriage"));
    let lift = |n: &str| {
        let v = mid(n);
        [v[0], v[1], v[2] - down]
    };
    let slide = node(lift("Gripper slide"));
    let corner = node([mid("Gripper slide")[0] + 8.0, jaw[1], c.middle("Jaw rail")[2] - down + 8.0]);
    let palm = node([jaw[0], jaw[1], c.middle("Jaw rail")[2] - down]);
    let tips = ["Jaw", "Jaw 2"].map(|_| node(jaw));
    let grip = node(jaw);
    let tab = node([jaw[0] + 1.0, jaw[1], table[2]]);
    let tray = node([jaw[0], jaw[1], mid("Tray")[2]]);
    let rail = node(jaw);
    let mut g = Grid::new(at);
    let (ux, uz) = ([1.0, 0.0, 0.0], [0.0, 0.0, 1.0]);
    let leg = Section::tube(ALUMINIUM, 0.04, 0.04, 0.004);
    for i in 0..4 {
        let (side, end) = (i / 2, if i % 2 == 0 { 1 } else { 4 });
        g.tag = "feet";
        g.spring(None, foot[i], g.at[foot[i]], k(spring::FOOT * 0.25, spring::FOOT * 0.25, spring::FOOT));
        g.tag = "legs";
        g.beam(foot[i], knee[i], &leg, ux);
        g.beam(knee[i], bed[side][end], &leg, ux);
    }
    for (a, b) in [(0, 2), (1, 3)] {
        g.beam(knee[a], knee[b], &Section::bar(ALUMINIUM, 0.006, 0.1), uz);
    }
    g.tag = "bed";
    for b in &bed {
        for w in b.windows(2) {
            g.beam(w[0], w[1], &Section::tube(ALUMINIUM, 0.06, 0.04, 0.004), uz);
        }
    }
    g.beam(bed[0][5], bed[1][5], &Section::tube(ALUMINIUM, 0.052, 0.034, 0.006), uz);
    let s = Section::tube(ALUMINIUM, 0.12, 0.04, 0.006);
    g.beam(sill[0], bed[0][2], &s, uz);
    g.beam(bed[0][2], bed[1][2], &s, uz);
    g.beam(bed[1][2], sill[1], &s, uz);
    g.tag = "portal";
    g.beam(sill[0], top[0], &Section::bar(ALUMINIUM, 0.03, 0.09), ux);
    g.beam(sill[1], top[2], &Section::tube(ALUMINIUM, 0.07, 0.09, 0.006), ux);
    let s = Section::tube(ALUMINIUM, 0.06, 0.1, 0.005);
    g.beam(top[0], top[1], &s, uz);
    g.beam(top[1], top[2], &s, uz);
    g.tag = "carriage";
    for n in ["Carriage block", "Carriage block 2", "Carriage block 3", "Carriage block 4"] {
        g.spring(Some(top[1]), car, m(mid(n)), k(spring::RAIL15, 0.0, spring::RAIL15));
    }
    g.spring(Some(top[1]), car, m(mid("Y nut")), k(0.0, spring::DRIVE_Y, 0.0));
    g.tag = "slide of the gripper";
    let r = spring::TILT12C * soft;
    let b = spring::MGN12C * soft;
    for n in ["Gripper block", "Gripper block 2"] {
        g.spring(Some(car), slide, m(lift(n)), [b, b, 0.0, r, r, r]);
    }
    g.spring(Some(car), slide, m(lift("Gripper nut")), k(0.0, 0.0, spring::DRIVE_Z));
    g.beam(slide, corner, &Section::bar(ALUMINIUM, 0.046, 0.016), ux);
    g.beam(corner, palm, &Section::bar(ALUMINIUM, 0.04, 0.008), uz);
    g.tag = "jaws";
    for (i, n) in ["Jaw block", "Jaw block 2"].iter().enumerate() {
        g.spring(Some(palm), tips[i], m(lift(n)), [0.0, b, b, r, r, r]);
        let screw = [lift(n)[0], jaw[1], c.middle("Jaw screw")[2] - down];
        g.spring(Some(palm), tips[i], m(screw), k(spring::DRIVE_JAW, 0.0, 0.0));
        // below the block the jaw is a bar of 16 x 8 mm, 40 mm long, wide side along the rail
        let bar = 3.0 * ALUMINIUM.0 * 0.016 * 0.008f64.powi(3) / 12.0 / 0.04f64.powi(3);
        g.spring(Some(tips[i]), grip, m(jaw), [bar, 4.0 * bar, 1e8, 1e2, 1e2, 1e2]);
    }
    g.tag = "table";
    for i in 1..=6 {
        let n = if i == 1 { "Table block".to_string() } else { format!("Table block {i}") };
        let v = mid(&n);
        // the table stands with the first tray under the tools
        let v = [v[0] - (table[0] + 155.0 - jaw[0]), v[1], v[2]];
        let b = &bed[usize::from(v[1] > 400.0)];
        let near = *b
            .iter()
            .min_by(|a, b| (g.at[**a][0] * 1000.0 - v[0]).abs().total_cmp(&(g.at[**b][0] * 1000.0 - v[0]).abs()))
            .unwrap();
        g.spring(Some(near), tab, m(v), k(0.0, spring::RAIL15, spring::RAIL15));
    }
    g.spring(Some(bed[0][5]), tab, m(mid("X nut")), k(spring::DRIVE_X, 0.0, 0.0));
    g.tag = "tray and nest";
    let t = spring::TRAY * soft;
    g.spring(Some(tab), tray, g.at[tray], [t, t, t, t * 0.02, t * 0.02, t * 0.02]);
    let t = spring::NEST * soft;
    g.spring(Some(tray), rail, g.at[rail], [t, t, t, t * 0.01, t * 0.01, t * 0.01]);
    // everything that is not a beam hangs on the nearest place of its group
    let mut hang = |group: &[&str], on: &[usize], skip: &[&str], dz: f64| {
        for q in
            c.parts.iter().filter(|q| group.contains(&q.group.as_str()) && !skip.iter().any(|n| q.name.starts_with(n)))
        {
            let v = m([(q.lo[0] + q.hi[0]) / 2.0, (q.lo[1] + q.hi[1]) / 2.0, (q.lo[2] + q.hi[2]) / 2.0 - dz]);
            let far = |i: usize| (0..3).map(|w| (g.at[i][w] - v[w]).powi(2)).sum::<f64>();
            let near = *on.iter().min_by(|a, b| far(**a).total_cmp(&far(**b))).unwrap();
            g.mass(near, v, q.kg, std::array::from_fn(|i| (q.hi[i] - q.lo[i]) / 1000.0));
        }
    };
    let beams = ["Bed tube", "Sill", "Portal leg", "Beam", "End beam", "Leg", "Foot"];
    let ground: Vec<usize> = bed.iter().flatten().copied().chain(top).collect();
    hang(&["base", "Pull", "Hook", "Shutter"], &ground, &beams, 0.0);
    hang(&["X"], &[tab], &["Tray"], 0.0);
    hang(&["Y", "Upright", "Bit U", "Side", "Bit S", "Probe"], &[car], &[], 0.0);
    hang(&["Gripper"], &[slide, palm], &[], down);
    hang(&["Jaw A"], &tips[..1], &[], down);
    hang(&["Jaw B"], &tips[1..], &[], down);
    let (v, w) = (g.at[tray], g.at[rail]);
    g.mass(tray, v, 10.0, [0.3, 0.7, 0.03]);
    g.mass(tab, v, 15.0, [0.6, 0.7, 0.05]);
    g.mass(rail, w, 0.8, [0.02, 0.47, 0.02]);
    g.mass(grip, w, 0.02, [0.02; 3]);
    Frame { grid: g, jaw: grip, rail }
}

impl Frame {
    fn apart(&self, u: &[f64]) -> P3 {
        let v = |n: usize| self.grid.moves(n, self.grid.at[n], u);
        let (a, b) = (v(self.jaw), v(self.rail));
        std::array::from_fn(|i| a[i] - b[i])
    }

    /// m for one newton between the jaws and the rail, each along its own way.
    fn gives(&self) -> P3 {
        std::array::from_fn(|w| {
            let mut f = vec![0.0; self.grid.size()];
            self.grid.load(self.jaw, self.grid.at[self.jaw], w, 1.0, &mut f);
            self.grid.load(self.rail, self.grid.at[self.rail], w, -1.0, &mut f);
            self.apart(&self.grid.solve(&f))[w].abs()
        })
    }

    /// m between jaws and rail while the frame speeds up with 1 m/s2, the worst of three directions.
    fn shaken(&self) -> f64 {
        (0..3).flat_map(|w| self.apart(&self.grid.solve(&self.grid.shaken(w)))).fold(0.0, |a, b| a.max(b.abs()))
    }
}

/// Stiffness and vibrations, for people who change the design.
pub fn stiff(d: &Design) {
    let f = frame(&Cell::of(d, "Axis"), 1.0);
    let um = |v: P3| v.map(|x| format!("{:.2}", x * 1e6)).join(" ");
    println!("um/N {}, um at 1 m/s2 {:.2}", um(f.gives()), f.shaken() * 1e6);
    for (w, s) in f.grid.modes().iter().take(6) {
        let names: Vec<_> = f.grid.shares(s).iter().take(4).map(|n| format!("{} {:.0} %", n.0, n.1 * 100.0)).collect();
        println!("    {:.0} Hz: {}", w / 2.0 / PI, names.join(", "));
    }
}

// --- rails

/// A rail that lies on its bar and is screwed down from its far end, while the jaws and two leaf springs press it against a ground
/// edge. Returns how far it is from a straight line in um while it lies in the nest, the same after it was taken out, and the largest gap in um
/// that the jaws left open where they pressed.
fn one_rail(d: &Design, long: f64, wide: (f64, f64), per_n: f64, dice: &mut Dice) -> (f64, f64, f64) {
    let g = |n: &str| p(d, n);
    let (step, hold) = (g("rail_step_mm"), g("hold_mm"));
    // grooves and holes take a quarter of its stiffness
    let ei = 0.75 * 210e3 * wide.1 * wide.0.powi(3) / 12.0; // N mm2
    let bar = 70e3 * g("bar_high_mm") * g("bar_mm").powi(3) / 12.0;
    let count = ((long - 10.0) / step).floor() as usize + 1;
    let ys: Vec<f64> = (0..count).map(|i| 5.0 + step * i as f64).collect();
    let mut at: Vec<f64> = ys.iter().flat_map(|y| [*y, y - hold]).chain([0.0, long]).filter(|y| *y >= 0.0).collect();
    at = sorted(at);
    at.dedup_by(|a, b| (*a - *b).abs() < 0.5);
    let of = |y: f64| at.iter().position(|a| (a - y).abs() < 0.6);
    let bow = g("bow_mm") * 1000.0 * (long / 300.0).powi(2) * (2.0 * dice.roll() - 1.0);
    // a person lays it beside the edge, up to 0.15 mm away
    let (lie, askew) = (75.0 + 40.0 * dice.roll(), (2.0 * dice.roll() - 1.0) * 50.0 / long);
    let free = |y: f64| lie + askew * (y - long / 2.0) + bow * (1.0 - 4.0 * ((y - long / 2.0) / long).powi(2));
    let (wave, phase) = (dice.between(160.0, 640.0), dice.between(0.0, 2.0 * PI));
    let edge: Vec<f64> = at.iter().map(|y| g("edge_um") * (2.0 * PI * y / wave + phase).sin()).collect();
    let n = 2 * at.len();
    let mut base = vec![0.0; n * n];
    for i in 0..at.len() - 1 {
        let l = at[i + 1] - at[i];
        let k = ei / l.powi(3);
        let e = [
            [12.0, 6.0 * l, -12.0, 6.0 * l],
            [6.0 * l, 4.0 * l * l, -6.0 * l, 2.0 * l * l],
            [-12.0, -6.0 * l, 12.0, -6.0 * l],
            [6.0 * l, 2.0 * l * l, -6.0 * l, 4.0 * l * l],
        ];
        (0..4).for_each(|a| (0..4).for_each(|b| base[(2 * i + a) * n + 2 * i + b] += k * e[a][b]));
    }
    let jaw = 1.0 / per_n / 1000.0; // N for one mm of the jaws
    let mut done: Vec<(usize, f64)> = vec![];
    let mut gap = 0.0f64;
    let mut shape = vec![0.0; n];
    for y in ys.iter().rev() {
        let mut k = base.clone();
        let mut f = vec![0.0; n];
        // the rail lies loose: friction on its bar is next to nothing
        (0..n).for_each(|i| k[i * n + i] += if i % 2 == 0 { 1e-2 } else { 1.0 });
        let mut pull = |i: usize, stiff: f64, to_um: f64| {
            k[2 * i * n + 2 * i] += stiff;
            f[2 * i] += stiff * (to_um - free(at[i])) / 1000.0;
        };
        // a leaf spring at each end, bent by 1 mm
        [0, at.len() - 1].iter().for_each(|i| pull(*i, g("clip_N"), -1000.0));
        done.iter().for_each(|(i, x)| pull(*i, 1e6, *x));
        let jaws = of(y - hold).filter(|_| y - hold >= 9.0);
        if let Some(i) = jaws {
            pull(i, jaw, -g("beside_um"));
        }
        let i = of(*y).expect("no node at a screw");
        f[2 * i] += g("slip_N") * dice.normal();
        // the edge only pushes: where the rail would go into it, it is held
        let mut touch: Vec<usize> = vec![];
        for _ in 0..30 {
            let (mut kk, mut ff) = (k.clone(), f.clone());
            for &i in &touch {
                kk[2 * i * n + 2 * i] += 2e4;
                ff[2 * i] += 2e4 * (edge[i] - free(at[i])) / 1000.0;
            }
            shape = solve(kk, ff);
            let next: Vec<usize> = (0..at.len()).filter(|i| shape[2 * i] * 1000.0 + free(at[*i]) < edge[*i]).collect();
            if next == touch {
                break;
            }
            touch = next;
        }
        let now = |i: usize| shape[2 * i] * 1000.0 + free(at[i]);
        if let Some(q) = jaws {
            gap = gap.max(now(q) - edge[q]);
        }
        done.push((i, now(i)));
    }
    // total shape, and how it springs back together with its bar
    let mut now: Vec<f64> = (0..at.len()).map(|i| shape[2 * i] * 1000.0 + free(at[i])).collect();
    done.iter().for_each(|(i, x)| now[*i] = *x);
    let share = ei / (ei + bar);
    let later: Vec<f64> = at.iter().zip(&now).map(|(y, x)| x * (1.0 - share) + share * free(*y)).collect();
    (band(&at, &now), band(&at, &later), gap)
}

/// Width of the band round the best straight line in which all points lie.
fn band(x: &[f64], y: &[f64]) -> f64 {
    let n = x.len() as f64;
    let (mx, my) = (x.iter().sum::<f64>() / n, y.iter().sum::<f64>() / n);
    let k = x.iter().zip(y).map(|(a, b)| (a - mx) * (b - my)).sum::<f64>()
        / x.iter().map(|a| (a - mx).powi(2)).sum::<f64>();
    let off: Vec<f64> = x.iter().zip(y).map(|(a, b)| b - my - k * (a - mx)).collect();
    off.iter().fold(f64::MIN, |a, b| a.max(*b)) - off.iter().fold(f64::MAX, |a, b| a.min(*b))
}

/// Gauss for a small symmetric system whose bandwidth is four.
fn solve(mut a: Vec<f64>, mut f: Vec<f64>) -> Vec<f64> {
    let n = f.len();
    for i in 0..n {
        for r in i + 1..n.min(i + 4) {
            let q = a[r * n + i] / a[i * n + i];
            if q != 0.0 {
                (i..n.min(i + 4)).for_each(|c| a[r * n + c] -= q * a[i * n + c]);
                f[r] -= q * f[i];
            }
        }
    }
    for i in (0..n).rev() {
        let s: f64 = (i + 1..n.min(i + 4)).map(|c| a[i * n + c] * f[c]).sum();
        f[i] = (f[i] - s) / a[i * n + i];
    }
    f
}

/// Share of good axes that are handed back, and of bad ones that pass.
fn run_in(d: &Design, dice: &mut Dice) -> (f64, f64) {
    let g = |n: &str| p(d, n);
    let n = 100_000;
    let (mut back, mut missed) = (0, 0);
    let refused = |drag: f64, play: f64, home: f64, dice: &mut Dice| {
        drag + g("current_Nm") / g("drag_Nm") * dice.normal() > g("drag_limit")
            || play + g("probe_um") * dice.normal() > g("play_limit_um")
            || home.abs() > g("home_mm")
    };
    for i in 0..n {
        let drag = 1.0 + g("drag_spread") * dice.normal();
        let play = (g("play_um") * dice.normal()).abs();
        let home = (2.0 * dice.roll() - 1.0) * g("home_mm");
        back += usize::from(refused(drag, play, home, dice));
        // one half runs too hard, the other half has too much play
        let (drag, play) = if i % 2 == 0 {
            (drag - 1.0 + dice.between(g("drag_bad"), g("drag_worst")), play)
        } else {
            (drag, g("play_bad_um") * (g("play_worst_um") / g("play_bad_um")).powf(dice.roll()))
        };
        missed += usize::from(!refused(drag, play, home, dice));
    }
    (back as f64 / n as f64, missed as f64 / n as f64)
}

fn putting(c: &Cell, d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    let f = frame(c, 0.85);
    let (gives, sway) = (f.gives(), f.shaken() * g("shake_mms2") / 1000.0 * 1e6);
    let slow = f.grid.modes().first().map_or(f64::NAN, |m| m.0 / 2.0 / PI);
    let mut dice = Dice::new(23);
    let (mut lies, mut later, mut gap) = (Worst::most(), Worst::most(), Worst::most());
    let (mut off, mut all) = (0, 0);
    for (name, wide) in [("MGN9", (9.0, 6.5)), ("MGN12", (12.0, 8.0))] {
        for long in [160.0, 320.0, 472.0, 632.0] {
            let got: Vec<_> = (0..200).map(|_| one_rail(d, long, wide, gives[0], &mut dice)).collect();
            let at = |v: Vec<f64>| sorted(v)[189];
            let text = format!("{name}, {long:.0} mm");
            lies.see(at(got.iter().map(|q| q.0).collect()), text.clone());
            later.see(at(got.iter().map(|q| q.1).collect()), text.clone());
            gap.see(at(got.iter().map(|q| q.2).collect()), text);
            off += got.iter().filter(|q| q.0 > g("straight_um")).count();
            all += got.len();
        }
    }
    let rub = 2.0 * g("friction") * g("grip_N");
    let press = g("beside_um") / gives[0] / 1e6;
    let (back, missed) = run_in(d, &mut dice);
    let tries = aim(d, &mut dice);
    let screws = heads(d, &mut dice);
    let list = d.rows("Axis/inputs/people.csv");
    let told = list.iter().find(|r| &r["name"] == "again").map_or(f64::NAN, |r| r.f("expected"));
    // an axis has about 20 upright screws or 12 lying ones
    let lost = 20.0 * tries[0].max(tries[1] * 0.6) / 1000.0;
    let sum = g("bad_axes") + back + lost + 20.0 * screws.0 + off as f64 / all as f64;
    vec![
        least("fitting.grip", "Friction of the jaws over what pushing a part onto its shaft needs", round(rub / g("push_N"), 2), "x", 1.2)
            .worst(format!("{rub:.0} N against {:.0} N", g("push_N")))
            .basis("two jaws, friction 0.15. Bearings are pressed in with the closed jaws, without friction"),
        most("fitting.closed", "Gap that is left between a rail and its edge where the jaws press, 19 of 20", gap.value().map(|v| round(v, 1)), "um", round(g("straight_um") / 3.0, 0))
            .worst(gap.at)
            .basis(format!("jaws push with {press:.0} N: they stand 0.2 mm beside the line and give way {:.1} um for 1 N", gives[0] * 1e6)),
        most("fitting.straight", "How far a rail is from a straight line while it lies in its nest, 19 of 20", lies.value().map(|v| round(v, 0)), "um", g("straight_um"))
            .worst(lies.at)
            .basis("rail screwed down from its far end against a ground edge, jaws press 48 mm beside each screw, 1,600 rails"),
        most("fitting.bent", "The same after the rail with its bar was taken out", later.value().map(|v| round(v, 0)), "um", 2.0 * g("straight_um"))
            .worst(later.at)
            .basis("rail and aluminium bar of 20 x 8 mm share the bow that the rail had")
            .note("So the bar has to be set straight again on the body of the machine. That stays with people and is in the count"),
        most("fitting.sway", "Movement between the jaws and a rail while the frame shakes hardest", round(sway, 2), "um", 5.0)
            .worst(format!("slowest vibration {slow:.0} Hz"))
            .basis("stand, portal, carriage, jaws, table and tray as beams and springs, springs at 85 %"),
        most("fitting.bad_axes", "Bad axes that pass the run-in", round(100.0 * missed, 1), "%", 10.0)
            .worst(format!("{:.2} % of the good ones are handed back", 100.0 * back))
            .basis("friction from the current of the motor, play and home switch with the probe, 100,000 good and bad axes")
            .note("How bad a bad axis is, is an assumption. Trial P30"),
        most("fitting.again", "Axes that the cell hands back to a person", round(100.0 * sum, 1), "%", 100.0 * told)
            .worst(format!("{:.1} % bad ones, {:.1} % for a screw that did not find its hole", 100.0 * g("bad_axes"), 100.0 * lost))
            .basis("rails, screws and run-in together. Limit: the expected count of inputs/people.csv"),
    ]
}

// --- the work

/// Hours of one line: taken by the cell, needed by people round it, first runs, and hours of the cell itself, by machine.
#[derive(Default, Clone)]
struct Hours {
    takes: f64,
    people: f64,
    cell: f64,
    axes: BTreeSet<(String, String)>,
}

fn count(d: &Design, case: &str) -> (BTreeMap<String, Hours>, usize) {
    let steps = d.rows("Axis/inputs/steps.csv");
    let men = d.rows("Axis/inputs/people.csv");
    let man = |n: &str| men.iter().find(|r| &r["name"] == n).map_or(f64::NAN, |r| r.f(case));
    let g = |n: &str| p(d, n);
    let key = |r: &Row| (r["axis"].to_string(), r["item"].to_string());
    let or = |v: f64| if v.is_nan() { 0.0 } else { v };
    // which trays an axis has, and which steps a tray of that kind does. A step without a tray stays with people
    let shape: BTreeMap<String, String> =
        d.rows("Axis/data/trays.csv").iter().map(|r| (r["name"].to_string(), r["template"].to_string())).collect();
    // each tray that goes into the lift for one line, and the axes that share it: (name of the tray, its part of it)
    let loads = d.rows("Axis/data/loads.csv");
    let mut many: BTreeMap<String, f64> = BTreeMap::new();
    for r in loads.iter() {
        *many.entry(r["load"].to_string()).or_default() += 1.0;
    }
    let mut trays: BTreeMap<(String, String), Vec<(String, f64)>> = BTreeMap::new();
    for r in loads.iter() {
        trays.entry(key(r)).or_default().push((r["tray"].to_string(), 1.0 / many[&r["load"]]));
    }
    let does = d.rows("Axis/inputs/tray_does.csv");
    let on_tray = |k: &(String, String), role: &str| {
        trays.get(k).is_some_and(|names| {
            names
                .iter()
                .filter_map(|t| shape.get(&t.0))
                .any(|t| does.iter().any(|r| &r["tray"] == t && &r["step"] == role))
        })
    };
    let mut out: BTreeMap<String, Hours> = BTreeMap::new();
    let mut kinds = BTreeSet::new();
    let mut straight = BTreeSet::new();
    // trays with the same nests count as one kind
    let nest: BTreeMap<String, String> = d
        .rows("Axis/data/trays.csv")
        .iter()
        .map(|r| (r["name"].to_string(), r.get("set").unwrap_or_default().to_string()))
        .collect();
    let nest = |t: &str| nest.get(t).filter(|s| !s.is_empty()).cloned().unwrap_or_else(|| t.to_string());
    // pieces of a step that stay with people, because no driver of this tray reaches them
    let less = |k: &(String, String), role: &str| {
        let of = |t: &(String, f64)| {
            does.iter()
                .find(|r| shape.get(&t.0).is_some_and(|s| &r["tray"] == s) && &r["step"] == role)
                .map(|r| or(r.f("less")))
        };
        trays.get(k).map_or(0.0, |t| t.iter().filter_map(of).fold(f64::NAN, f64::min).max(0.0))
    };
    let mut see = |k: (String, String), role: String, n: f64, long: f64, minutes: f64| {
        let Some(s) = steps.iter().find(|s| s["role"] == role) else { return };
        let share = s.f(case);
        if share <= 0.0 || !on_tray(&k, &role) {
            return;
        }
        let left = (n - less(&k, &role)).max(0.0);
        let (n, minutes) = (left, minutes * left / n);
        let h = out.entry(k.0.split('/').next().unwrap_or_default().to_string()).or_default();
        h.takes += minutes * share / 60.0;
        let bracket = role.starts_with("bracket");
        if !role.starts_with("straight") {
            h.people += if role == "small part" { n * man("screw") } else { n * man("lay") } / 60.0;
            if !bracket {
                h.axes.insert(k.clone());
                kinds.extend(trays[&k].iter().map(|t| nest(&t.0)));
            }
        }
        let screws = match &s["screws"] {
            "rail" => long / g("rail_step_mm"),
            "rack" => long / 72.5,
            v => num(v),
        };
        let mut sec =
            screws * if &s["screws"] == "rail" || &s["screws"] == "rack" { g("rail_screw_s") } else { g("screw_s") };
        if role == "rail" {
            h.people += n * screws * man("screw") / 60.0;
            sec += g("map_s") / n;
        }
        sec += s.f("pushes") * g("push_s") + s.f("clamps") * g("clamp_s");
        h.cell += n * sec / 3600.0;
    };
    for r in d.rows("Parts/mechanics.csv").iter() {
        let (role, n) = (r["role"].to_string(), or(r.f("quantity")));
        let long = r["detail"].split(' ').next().map_or(0.0, num);
        let each = steps.iter().find(|s| s["role"] == role).map_or(0.0, |s| s.f("min_each"));
        if n > 0.0 {
            see(key(r), role.clone(), n, or(long), n * each);
        }
        if ["linear unit", "rail", "rack", "ball screw and nut"].contains(&role.as_str()) && straight.insert(key(r)) {
            see(key(r), format!("straight {role}"), 1.0, 0.0, 15.0);
        }
    }
    for r in d.rows("Stages/adapters.csv").iter() {
        let made = !r["no"].is_empty();
        let role = format!("bracket {} {}", if made { "made" } else { "plain" }, &r["role"]);
        see(key(r), role, 1.0, 0.0, if made { 8.0 } else { 3.0 });
    }
    let moves = ["screw_drive", "bought_unit", "inline_unit", "inline_drive"]; // their motor runs in the cell
    let of = |t: &str| shape.get(t).map_or("", |s| s.as_str());
    for h in out.values_mut() {
        let names = || h.axes.iter().flat_map(|k| &trays[k]);
        let n = names().count() as f64;
        let part: f64 = names().map(|t| t.1).sum();
        // the nests of this tray stay on it
        let fill = |t: &str| if of(t) == "rail_lanes" { man("tray_same") } else { man("tray") };
        let filled: f64 = names().map(|t| t.1 * fill(&t.0)).sum();
        let runs = names().filter(|t| moves.contains(&of(&t.0))).count() as f64;
        let again = h.axes.len() as f64 * man("again") * man("again_min");
        h.people += (runs * man("plug") + filled + n * man("out") + again) / 60.0;
        let sec = part * (g("tray_s") + g("bits") * g("bit_s")) + n * g("look_s") + runs * g("runin_s");
        h.cell = (h.cell + sec / 3600.0) / g("ready");
    }
    (out, kinds.len())
}

/// Price of the cell in US$ with freight and reserve, of its share of the lift, and of what it wears out for one line.
pub fn cost(d: &Design) -> [f64; 3] {
    let more = d.rows("Axis/inputs/more.csv");
    let kg = |n: &str| more.iter().find(|r| &r["item"] == n).map_or(f64::NAN, |r| r.f("usd"));
    let mut parts = 0.0;
    for r in d.rows("Axis/data/parts.csv").iter() {
        parts += match &r["make"] {
            "buy" => r.f("usd").max(0.0),
            _ if r["material"].starts_with("EN AW") => r.f("kg") * kg("aluminium") * 1.4,
            _ => r.f("kg") * kg("steel") * 1.4,
        };
    }
    let sum = |how: &str| more.iter().filter(|r| &r["how"] == how).map(|r| r.f("pieces") * r.f("usd")).sum::<f64>();
    // cabinet, wires, computer and safety circuit stand in lists of their own. The cell pays for what it shares with the lift
    let wires = |cell: &str| super::cost::wires(d, "AxisCabinet", cell);
    // freight, duty and spares of 10.5 % and the reserve of 20 %, as for the line. The lift has them in its price
    let whole = super::first_line::CELL;
    [
        (parts + sum("cell") + wires("Axis") + wires("all")) * whole,
        sum("lift") + wires("Lift") * whole,
        sum("line") * whole,
    ]
}

fn work(c: &Cell, d: &Design) -> Vec<Finding> {
    let g = |n: &str| p(d, n);
    // the played moves against the seconds of the list
    let mut slow = Worst::most();
    let moves = d.rows("Axis/data/moves.csv");
    let names: BTreeSet<&str> = moves.iter().map(|r| &r["motor"]).collect();
    for name in names {
        let n = |what: &str| moves.iter().filter(|r| &r["motor"] == name && r["what"].contains(what)).count() as f64;
        let turns = n("turns the screw");
        let clamps = n("bit into the clamp screw") + n("bit through the window");
        let held = n("against its edge");
        let bits = n("takes the bit");
        let pushes = n("takes the ") - bits;
        let trays = n("pulls it in");
        let played = timing(c, d, name).values().sum::<f64>() + turns * g("rest_s");
        // the probe also takes a while to feel the play. That is part of the run-in
        let told = clamps * g("clamp_s")
            + held * g("rail_screw_s")
            + (turns - clamps - held) * g("screw_s")
            + pushes * g("push_s")
            + bits * g("bit_s")
            + n("along the r") * g("map_s")
            + trays * g("tray_s")
            + (1.0 - trays) * 20.0;
        slow.see(played / told, format!("{name}: {played:.0} s played, {told:.0} s in the list"));
    }
    let list = d.rows("Axis/data/work.csv");
    let (mut off, mut net, mut cell_h) = (Worst::most(), [0.0; 3], 0.0);
    let mut text = String::new();
    for (i, case) in ["poor", "expected", "best"].into_iter().enumerate() {
        let (mine, kinds) = count(d, case);
        let men = d.rows("Axis/inputs/people.csv");
        let first = men.iter().find(|r| &r["name"] == "first").map_or(f64::NAN, |r| r.f(case)) * kinds as f64 / 60.0;
        let sum = |f: &dyn Fn(&Hours) -> f64| mine.values().map(f).sum::<f64>();
        let told = |k: &str| list.iter().filter(|r| &r["count"] == case).map(|r| r.f(k)).sum::<f64>();
        for (what, a, b) in [
            ("taken", sum(&|h| h.takes), told("takes_h")),
            ("people", sum(&|h| h.people), told("people_h")),
            ("cell", sum(&|h| h.cell), told("cell_h")),
            ("first line", first, told("first_h")),
        ] {
            off.see(100.0 * (b / a - 1.0).abs(), format!("{case}, {what}: {b:.1} h in the list, {a:.1} h counted"));
        }
        net[i] = sum(&|h| h.takes) - sum(&|h| h.people);
        if case == "expected" {
            cell_h = sum(&|h| h.cell);
            let axes = sum(&|h| h.axes.len() as f64);
            text = format!(
                "{:.0} h taken from people, {:.0} h needed round the cell, {axes:.0} axes of {kinds} kinds",
                sum(&|h| h.takes),
                sum(&|h| h.people)
            );
        }
    }
    let all: f64 = d.rows("Stages/time.csv").iter().map(|r| r.f("fit_h")).sum();
    // price
    let [cell, lift, wear] = cost(d);
    let price = cell + lift;
    // both sides with the crew that is cheapest for them
    let runs = d.rows("Axis/data/saving.csv");
    let pay = |gauge: &str, case: &str| {
        (runs.iter())
            .find(|r| &r["gauge_cell"] == gauge && r["case"].starts_with(case) && &r["best"] == "yes")
            .map_or(f64::NAN, |r| r.f("pay_usd"))
    };
    let mut lines = Worst::most();
    let mut each = vec![];
    for gauge in ["no", "yes"] {
        let saves = |case: &str| pay(gauge, "by hand") - pay(gauge, case) - wear;
        let (first, later) = (saves("expected, first"), saves("expected, later"));
        // a cell that saves nothing never pays. A negative number of lines would look better than a good one
        let n = match () {
            _ if first >= price => price / first,
            _ if later > 0.0 => 1.0 + (price - first) / later,
            _ => NEVER,
        };
        let with = if gauge == "yes" { "with" } else { "without" };
        lines
            .see(n, format!("{with} the gauge cell: US${first:.0} at the first line, US${later:.0} at each later one"));
        each.push(saves("poor"));
    }
    vec![
        most("fitting.pace", "Time of the played moves over the time in the count", slow.value().map(|v| round(v, 2)), "x", 1.0)
            .worst(slow.at)
            .basis("data/moves.csv with speeds and starts of data/axes.csv, and a rest at each screw"),
        most("fitting.count", "Difference between the list of the work and the same work counted again", off.value().map(|v| round(v, 2)), "%", 1.0)
            .worst(off.at)
            .basis("Parts/mechanics.csv, Stages/adapters.csv and the trays of each axis against data/work.csv, for all three counts"),
        least("fitting.share", "Hours at the axes that a later line really saves, of all of them", round(100.0 * net[1] / all, 1), "%", 12.0)
            .worst(format!("{:.0} of {all:.0} h. {text}", net[1]))
            .basis("step by step, inputs/steps.csv and people.csv, only steps that a tray of the axis really does")
            .note(format!("Poor count {:.0} h, best count {:.0} h. All minutes are assumptions", net[0], net[2])),
        most("fitting.time", "Days with two shifts that the cell works for one line", round(cell_h / 16.0, 1), "days", 10.0)
            .worst(format!("{cell_h:.0} h, ready {:.0} % of the time", 100.0 * g("ready")))
            .basis("two trays wait in it at most, so it works little at night. Limit: a third of the time in which a line is built"),
        most("fitting.parts_price", "Price of the axis cell with its lift, their cabinet and wires", round(price, 0), "US$", 4500.0)
            .worst(format!("US${cell:.0} for the cell, US${lift:.0} for the lift"))
            .basis("data/parts.csv, inputs/more.csv and Electrical/AxisCabinet, with freight and 20 % reserve")
            .note("It replaces no bought part, so it comes on top of the parts of a line (finding F111)"),
        most("fitting.saving", "Lines until the pay that is saved covers the price", lines.value().map(|v| round(v, 2)), "lines", g("paid_lines"))
            .worst(lines.at)
            .basis("plan of the line with faults, data/saving.csv, both sides with their cheapest crew")
            .note(format!("With the poor count a line saves only US${:.0} to US${:.0}, and the cell does not pay", each[0].min(each[1]), each[0].max(each[1]))),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_small_solver_solves() {
        // 2 -1 0 / -1 2 -1 / 0 -1 2 times 1 2 3
        let x = solve(vec![2.0, -1.0, 0.0, -1.0, 2.0, -1.0, 0.0, -1.0, 2.0], vec![0.0, 0.0, 4.0]);
        assert!(x.iter().zip([1.0, 2.0, 3.0]).all(|(a, b)| (a - b).abs() < 1e-12), "{x:?}");
    }

    #[test]
    fn a_line_has_no_band_and_a_bow_has_its_height() {
        let x: Vec<f64> = (0..101).map(f64::from).collect();
        assert!(band(&x, &x.iter().map(|x| 3.0 - 0.2 * x).collect::<Vec<_>>()) < 1e-9);
        let bow: Vec<f64> = x.iter().map(|x| 1.0 - ((x - 50.0) / 50.0).powi(2)).collect();
        assert!((band(&x, &bow) - 1.0).abs() < 1e-9);
    }

    #[test]
    fn a_straight_rail_follows_its_edge_and_weak_jaws_leave_a_gap() {
        let d = Design::here();
        let quiet = d.with(
            "Axis/inputs/process.csv",
            crate::table::Edit::Rows(std::sync::Arc::new(|v: &mut Vec<Row>| {
                v.iter_mut()
                    .filter(|r| ["bow_mm", "edge_um", "slip_N"].contains(&&r["name"]))
                    .for_each(|r| r.set("value", 0));
            })),
        );
        // jaws as they are: 5 um for each newton. Much stiffer ones would push the edge itself away
        let (lies, later, _) = one_rail(&quiet, 472.0, (9.0, 6.5), 5e-6, &mut Dice::new(1));
        assert!(lies < 3.0 && later < 10.0, "{lies} {later}");
        let mean = |k: f64| {
            let mut dice = Dice::new(1);
            (0..60).map(|_| one_rail(&d, 632.0, (12.0, 8.0), k, &mut dice).2).sum::<f64>()
        };
        assert!(mean(1e-4) > mean(5e-6));
    }

    #[test]
    fn a_softer_cell_gives_way_more() {
        let c = Cell::of(&Design::here(), "Axis");
        let (a, b) = (frame(&c, 1.0), frame(&c, 0.5));
        assert!((0..3).all(|i| b.gives()[i] > a.gives()[i]));
    }

    #[test]
    fn sharper_limits_hand_more_back() {
        let d = Design::here();
        let (back, missed) = run_in(&d, &mut Dice::new(2));
        assert!(back < 0.01 && missed < 0.2, "{back} {missed}");
    }
}
