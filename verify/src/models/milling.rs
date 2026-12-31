//! Can the mill cell do the work that a line needs: force, power, accuracy, days, chips and money? And do its programs cut
//! the same shape as those of the big mill? Values and assumptions are in design/Mill/inputs.

use std::collections::{BTreeMap, HashMap};
use std::f64::consts::PI;

use super::chatter::{Cutter, HOLDER, RESERVE, feed, mills_of, press};
use super::motorcell::{Cell, margins};
use super::pallet::{loaded, size};
use super::{cost, first_line};
use crate::judge::{Finding, Worst, least, most, none, round};
use crate::table::{Design, Row, list, num, re};

/// A mill whose work is judged: its folder, the start of the names of its checks, and the table that says what lies on it.
#[derive(Clone, Copy)]
pub struct Work {
    pub folder: &'static str,
    pub area: &'static str,
    pub plan: &'static str,
}

const CELL: Work = Work { folder: "Mill", area: "milling", plan: "pallets" };

impl Work {
    fn rows(&self, d: &Design, name: &str) -> crate::table::Rows {
        d.rows(&format!("{}/data/{name}.csv", self.folder))
    }
}

pub fn process(d: &Design, name: &str) -> f64 {
    let rows = d.rows("Mill/inputs/process.csv");
    rows.iter().find(|r| &r["name"] == name).unwrap_or_else(|| panic!("no value {name}")).f("value")
}

/// Largest force along and across the cut, N, of one tooth that takes layers as deep as the table allows.
pub fn tooth_force(t: &Cutter, m: &Row, r: &Row, wide: f64, deep: f64) -> (f64, f64) {
    let rpm = r.f("rpm");
    let wide = wide.max(0.01);
    let lead = t.lead.to_radians().sin();
    let full = feed(t, m, rpm) * 60.0 / rpm / t.flutes * lead;
    let chip = full * if wide >= 0.5 { 1.0 } else { 2.0 * (wide * (1.0 - wide)).sqrt() };
    let f = press(m, chip) * 1e-6 * chip * deep / lead;
    (f, f * m.f("radial"))
}

/// Power of a cut at full feed in W. w: share of the diameter, deep in mm.
fn watts(m: &Row, t: &Cutter, rpm: f64, w: f64, deep: f64) -> f64 {
    let chip = 0.6 * feed(t, m, rpm) * 60.0 / rpm / t.flutes * t.lead.to_radians().sin();
    press(m, chip) * 1e-6 * (w * t.dia * deep * feed(t, m, rpm)) / 1000.0
}

/// Depth in mm that the spindle can pull at full feed with the share of its torque and power that a program may use.
pub fn pulls(d: &Design, m: &Row, t: &Cutter, rpm: f64, w: f64) -> f64 {
    let p = |n: &str| process(d, n);
    p("use") * p("spindle_W").min(p("spindle_Nm") * rpm * PI / 30.0) / watts(m, t, rpm, w, 1.0)
}

/// Force in N along the spindle with which a push across, some mm below the nose, wedges a cone 7:24 out of its seat.
///
/// The walls of the seat keep the cone from tipping. They push back near both ends of it, each push spread like a triangle, so
/// their middles lie two thirds of the length apart. The slope of the walls turns both pushes into a force out of the seat.
/// Friction would hold the cone and is left out.
pub fn wedges(push: f64, below: f64, long: f64) -> f64 {
    push * (2.0 * below + long) / (long * 2.0 / 3.0) * 7.0 / 48.0
}

/// The hardest cut that the depths allow: torque over that of the spindle, watts, push across in N, and pull on the cone.
pub fn hardest(d: &Design, k: Work) -> (Worst, Worst, Worst, Worst) {
    let p = |n: &str| process(d, n);
    let spindle = d.rows("Mill/inputs/spindle.csv");
    let s = |n: &str| spindle.iter().find(|r| &r["name"] == n).expect("a value of the spindle").f("value");
    let (pull, long) = (s("pull_N"), s("cone_long"));
    let mut seat = Worst::most();
    let table = k.rows(d, "depths");
    let metals = d.rows("Mill/inputs/metals.csv");
    let (mut torque, mut power, mut push) = (Worst::most(), Worst::most(), Worst::most());
    for t in mills_of(d, k.folder) {
        for m in metals.iter() {
            let Some(r) = table.iter().find(|r| r["cutter"] == *t.id && r["metal"] == m["metal"]) else { continue };
            let rpm = r.f("rpm");
            let at = |w: f64| format!("{} in {}, {:.0} % wide", t.id, &m["metal"], 100.0 * w);
            for (w, name) in [(1.0, "d100"), (0.6, "d60"), (0.03, "d3")] {
                if t.feed && w < 0.1 {
                    continue; // it never touches a finished wall
                }
                // the wall may move by off_mm, or by half of the skin that a later cut takes away
                let off = if t.feed { 0.15 } else { p("off_mm") };
                let (f, _) = tooth_force(&t, m, r, w, 1.0);
                let side = (1.0 + (m.f("radial") * t.lead.to_radians().sin()).powi(2)).sqrt();
                let strength = p("cutter_MPa") * PI * (0.8 * t.dia).powi(3) / 32.0; // N mm
                let arm = t.reach.min(t.edge + 4.0);
                let deep =
                    (RESERVE * r.f(name)).min(off * r.f("tip") * 1000.0 / (f * side)).min(strength / arm / (f * side));
                let (f, _) = tooth_force(&t, m, r, w, deep);
                // of three teeth no more than two cut at once
                let n = f * side * if w > 0.5 { 2.0 } else { 1.0 };
                push.see(n, at(w));
                // flutes of 45 degrees or less pull an end mill down with no more than the push across. The flat edge of a
                // high-feed cutter pushes up the spindle, and that help is left out
                let down = if t.feed { 0.0 } else { n };
                seat.see((wedges(n, HOLDER + t.out, long) + down) / pull, format!("{}, {n:.0} N", at(w)));
                let watt = watts(m, &t, rpm, w, deep);
                power.see(watt, at(w));
                torque.see(watt / (rpm * PI / 30.0) / p("spindle_Nm"), at(w));
            }
        }
    }
    (torque, power, push, seat)
}

/// Forces of the cuts on spindle and clamps.
fn forces(d: &Design) -> Vec<Finding> {
    let p = |n: &str| process(d, n);
    let (torque, power, push, seat) = hardest(d, CELL);
    // clamps: the motor turns a worm, the worm a shaft with cams, they press the pallet up against two lips
    let motor =
        d.rows("Motors/data/motors.csv").iter().find(|r| &r["motor"] == "M42").map_or(f64::NAN, |r| r.f("hold_Nm"))
            * 0.7;
    let turn = motor * 30.0 * p("worm_eff");
    let mu = 0.12;
    let press_n = turn / (0.0015 + mu * (0.0123 + 0.010));
    let hold = 2.0 * 2.0 * 0.15 * press_n;
    vec![
        most("milling.torque", "Torque of the hardest cut over the torque of the spindle", torque.value(), "x", 0.8)
            .worst(torque.at)
            .basis("depths of data/depths.csv, inputs/metals.csv, 0.88 Nm from offers for spindles of this kind"),
        most("milling.cone_seat", "Pull of the hardest cut on the cone of its tool holder over the pull of the spindle", seat.value(), "x", 0.5)
            .worst(seat.at)
            .basis("cone 7:24, 32 mm long, 1,800 N of disc springs (inputs/spindle.csv), walls of the seat without friction, flutes of 45 degrees on the end mills")
            .note("The pull is an assumption. A scale at the pull stud measures it in trial P20"),
        least("milling.clamp", "Friction of the pallet clamps over the hardest cut", hold / push.v, "x", 2.0)
            .worst(format!("{hold:.0} N against {:.0} N, {}", push.v, push.at))
            .basis("own motor M42 at 0.7 of its holding torque, worm 30:1, cams with 1.5 mm, friction 0.15 on lips and bars"),
        most("milling.spindle_W", "Power of the hardest cut", power.value(), "W", p("use") * p("spindle_W"))
            .worst(power.at)
            .basis("cutting pressure times metal in a second"),
    ]
}

/// Own motors on the axes, with the forces of the cut and full pallets.
fn drives(c: &Cell, d: &Design) -> Finding {
    let pallet = 20.0; // kg, 8 of it is the pallet
    let low = margins(c, d, &|a| match a.name.as_str() {
        "X" => (300.0, 0.0, None),
        "Y" => (300.0, pallet, None),
        // an end mill pulls the spindle down, or a drill pushes it up against its own weight
        "Z" => (f64::max(250.0, process(d, "drill_N") - 2.0 * 9.81 * c.load("Z")), 0.0, None),
        // a motor on each side: half of the pallets, less half of what the motor itself would count twice
        "Lift" => (0.0, (3.0 * pallet - c.load("Lift")) / 2.0, None),
        "Arm" => (pallet * 9.81 * 0.15 * 0.125, 0.0, Some(pallet * 0.125 * 0.125)),
        "Disc" => (0.6, 0.0, Some(16.0 * 0.3 * 0.138 * 0.138)),
        _ => (0.0, 0.0, None),
    });
    least("milling.axes", "Torque of an unlucky own motor over the hardest move of each axis", low.value(), "x", 1.3)
        .worst(low.at)
        .basis("300 N of cutting force, 550 N of a drill, pallets of 20 kg, curves of design/Motors/data/motors.csv")
}

/// Times of the played moves against those that the plan counts for a change of cutter and of pallet.
fn handling(c: &Cell, d: &Design) -> Finding {
    let p = |n: &str| process(d, n);
    let mut at = c.home();
    let (mut change, mut changes, mut swap, mut swaps) = (0.0, 0.0, 0.0, 0.0);
    let mut before = String::new();
    for r in d.rows("Mill/data/moves.csv").iter() {
        let s = c.takes(&r["to"], &mut at) + if r["act"].is_empty() { 0.1 } else { 0.0 }; // 0.1 s until all stand still
        match &r["station"] {
            "change" | "measure" => change += s,
            "swap" => swap += s,
            _ => {}
        }
        changes += (&r["station"] == "measure" && before != "measure") as u8 as f64;
        swaps += (&r["station"] == "swap" && &r["what"] == "clamped") as u8 as f64;
        before = r["station"].into();
    }
    // the moves take one cutter after the other, a program may need the one across the disc. The spindle stops and starts, 0.5 s for each grip
    let across = {
        let mut at = c.home();
        c.takes("Disc=180", &mut at)
    };
    let one = change / changes + across + 2.0 * p("speed_up_s") + 1.0;
    let two = swap / swaps;
    most(
        "milling.handling",
        "Played time of a change of cutter or pallet over the time in the plan",
        (one / p("change_s")).max(two / p("swap_s")),
        "x",
        1.0,
    )
    .worst(format!("cutter {one:.1} s of {} s, pallet {two:.0} s of {} s", p("change_s"), p("swap_s")))
    .basis("data/moves.csv with speed and acceleration of data/axes.csv")
}

/// Errors of a size between two milled faces, against the general tolerance.
fn accuracy(d: &Design) -> Finding {
    let p = |n: &str| process(d, n);
    let mut far = Worst::most();
    for (size, tolerance) in [(6.0, 0.1), (30.0, 0.2), (120.0, 0.3), (400.0, 0.5), (468.0, 0.8)] {
        let parts: [f64; 6] = [
            0.052 * size / 300.0,         // pitch of a rolled screw C7
            size * 23.6e-6 * p("warm_K"), // aluminium, warmer than when it is measured
            2.0 * p("off_mm") * 0.5,      // both walls give way. Half of it is always there and is measured away
            0.02 + 0.01,                  // diameter of the cutter, and its run-out in the holder
            0.01,                         // backlash of two nuts
            0.02 * size / 300.0,          // corners out of square
        ];
        let sum: f64 = parts.iter().sum();
        far.see(sum / tolerance, format!("size of {size:.0} mm: {sum:.3} mm of {tolerance} mm"));
    }
    most("milling.accuracy", "All errors of a milled size, added up, over the general tolerance", far.value(), "x", 1.0)
        .worst(far.at)
        .basis("ISO 2768-m. Screw C7, 5 K of warmth, 0.05 mm of push, cutter 0.02 mm, run-out 0.01 mm (assumptions)")
        .note("Fits for bearings and pins are bored and reamed, and measured by a person. Trial P18")
}

/// The pallets of a line: are they possible, and how long do they take?
fn pallets(d: &Design) -> Vec<Finding> {
    let p = |n: &str| process(d, n);
    let (rows, work) = (d.rows("Mill/data/pallets.csv"), d.rows("Mill/data/work.csv"));
    let mut bad = vec![];
    let (mut busy, mut people, mut hours, mut chips) = (0.0, 0.0, [0.0; 2], [0.0; 2]);
    let mut made: BTreeMap<String, usize> = BTreeMap::new();
    for (l, r) in loaded(d).iter().zip(rows.iter()) {
        let steel = &r["metal"] == "steel";
        for (i, q) in l.blanks.iter().enumerate() {
            let (name, w) = (q.name.as_str(), &q.work);
            *made.entry(name.to_string()).or_default() += 1;
            if w["metal"] != r["metal"] {
                bad.push(format!("pallet {}: steel and aluminium together", &r["pallet"]));
            }
            // a cutter of 10 mm must pass beside blanks that are milled all round
            let side = if &w["kind"] == "outline" { 16.0 } else { 0.0 };
            if q.u < side || q.u + q.a > size(d, "long") - side || q.v < 0.0 || q.v + q.b > size(d, "wide") {
                bad.push(format!("pallet {}: {name} stands over the edge", &r["pallet"]));
            }
            let gap = p("gap") - 0.05;
            if l.blanks[..i].iter().any(|o| {
                q.u < o.u + o.a + gap && o.u < q.u + q.a + gap && q.v < o.v + o.b + gap && o.v < q.v + q.b + gap
            }) {
                bad.push(format!("pallet {}: {name} stands too close to another blank", &r["pallet"]));
            }
            hours[steel as usize] += w.f("seconds") / 3600.0;
            chips[steel as usize] += w.f("cut_mm3") / 1e6;
        }
        let tools: Vec<&str> = r["cutters"].split_whitespace().collect();
        if tools.len() > 15 {
            bad.push(format!("pallet {}: {} cutters for 15 places", &r["pallet"], tools.len()));
        }
        busy += r.f("cut_s")
            + p("swap_s")
            + (tools.len() as f64 + 1.0) * p("change_s")
            + l.blanks.len() as f64 * p("probe_s");
        people += r.f("people_s") / 3600.0;
    }
    for r in d.rows("Mill/data/parts_in_reach.csv").iter() {
        // every side of a part that the cell makes must lie on some pallet, as often as the part is needed
        let sides = work
            .iter()
            .filter(|w| w["part"] == r["part"] && w["program"].starts_with(&r["source"]) && w.f("seconds") > 0.0);
        for w in sides {
            let n = made.get(&w["program"] as &str).copied().unwrap_or(0);
            if n != r.f("pieces") as usize {
                bad.push(format!("{}: on {n} pallets, needed {}", &w["program"], &r["pieces"]));
            }
        }
    }
    let days = busy / 3600.0 / p("day_h") / p("stops") * (1.0 + p("scrap"));
    let loose = [8.0, 6.0]; // litres of loose chips for one of solid metal: short chips of a small mill
    let day = |i: usize| chips[i] * loose[i] / (hours[i] * 1.4 / 24.0); // litres in a day of that metal
    let empty = 0.028 * 1000.0 / day(0).max(day(1)) * 24.0;
    let reach = d.rows("Mill/data/reach.csv");
    let count = |f: &dyn Fn(&Row) -> bool| reach.iter().filter(|r| f(r)).map(|r| r.f("pieces")).sum::<f64>();
    let share = count(&|r| &r["result"] == "made in the cell") / count(&|_| true);
    let wear = hours[0] / p("wear_h_soft") + hours[1] / p("wear_h_steel");
    vec![
        none("milling.pallets", "Pallets that cannot be milled as planned", "faults", &bad, 4)
            .basis("data/pallets.csv: room, gap, 15 cutters, one metal, every side of every part"),
        most("milling.days", "Days that the cell needs for its share of a line", round(days, 1), "days", 26.9)
            .worst(format!(
                "{:.0} h of cutting in aluminium, {:.0} h in steel, {:.0} h with everything, {people:.0} h of people",
                hours[0],
                hours[1],
                busy / 3600.0
            ))
            .basis("programs as converted, 90 % ready, 4 % scrap. The line must stand within 30 days"),
        least(
            "milling.share",
            "Share of the parts with milling programs that the cell makes",
            round(share, 3),
            "x",
            0.5,
        )
        .worst(format!("{:.0} pieces are too big", count(&|r| &r["result"] == "too big")))
        .basis("data/reach.csv. A part counts only if the cell makes all its sides"),
        least("milling.chips", "Hours until the chip bin is full", round(empty, 1), "h", 3.0)
            .worst(format!("{:.0} kg of chips in all", chips[0] * 2.7 + chips[1] * 7.85))
            .basis("28 l, chips take up 8 times the room of solid aluminium and 6 times that of steel (assumption)")
            .note("Another bin for each metal. Dust of aluminium with sparks of steel can burn (finding F112)"),
        most("milling.wear", "End mills that a line uses up", round(wear, 0), "pieces", 60.0)
            .basis("20 h of cutting in aluminium and 3 h in steel for one (assumptions)"),
    ]
}

/// Price of the mill cell in US$ with freight and reserve, and that of its parts and material alone.
pub fn cost(d: &Design) -> (f64, f64) {
    let more = d.rows("Mill/inputs/more.csv");
    let lines = d.rows("data/cost_lines.csv");
    let drive = lines.iter().find(|l| &l["name"] == "CL57E-4A").expect("price of a drive").f("each_USD");
    let (mut parts, mut steps) = (0.0, 0.0);
    for r in d.rows("Mill/data/parts.csv").iter() {
        parts += if &r["make"] == "buy" { r.f("usd") } else { 0.0 };
        steps += (&r["make"] == "buy" && ["M42", "M57"].iter().any(|m| r["material"].starts_with(m))) as u8 as f64;
    }
    let (metal, shops) = cost::blanks(d, "Mill");
    parts += metal + shops;
    // as many of each cutter as the work of one line wears out or needs
    let price: HashMap<String, f64> =
        d.rows("Mill/inputs/cutters.csv").iter().map(|r| (r["id"].to_string(), r.f("usd"))).collect();
    let cutters: f64 =
        d.rows("Mill/data/cutters_used.csv").iter().map(|r| r.f("pieces") * price[&r["cutter"] as &str]).sum();
    let extra: f64 = more.iter().filter(|r| &r["how"] == "cell").map(|r| r.f("pieces") * r.f("usd")).sum();
    let drives = (steps / 4.0_f64).ceil() * drive;
    // freight, duty and spares of 10.5 % and the reserve of 20 %, as for the line
    ((parts + extra + cutters + drives) * super::first_line::CELL, parts + drives)
}

/// Its own wires over the lump sums in its price, with freight and reserve. What it shares with the other cells in their cabinet is not in it:
/// they need that without it too.
pub fn wires(d: &Design) -> f64 {
    cost::wires(d, "Cells", "Mill") * super::first_line::CELL
}

/// What the cell costs and what it saves.
fn price(d: &Design) -> Vec<Finding> {
    let (cell, bare) = cost(d);
    let wired = cell + wires(d);
    let lines = d.rows("data/cost_lines.csv");
    let listed = |n: &str| lines.iter().find(|l| &l["name"] == n).unwrap_or_else(|| panic!("no price of {n}"));
    let total = cost::bought(&first_line::first(d));
    let cases = d.rows("Mill/data/saving.csv");
    let case = |mills: f64, cells: f64| {
        cases.iter().find(|r| r.f("mills") == mills && r.f("cell") == cells).expect("a case of saving.csv")
    };
    let (before, after) = (case(3.0, 0.0), case(2.0, 1.0));
    let third = listed("Third used mill, smaller").f("each_USD");
    let gain = before.f("pay_usd") - after.f("pay_usd") + third;
    vec![
        most("milling.price_line", "Price of the parts of the first line with the mill cell and no other", round(total + cell, 0), "USD", cost::LIMIT)
            .worst(format!("the cell alone US${cell:.0}, of it US${bare:.0} for parts and material"))
            .basis("data/cost_parts_only.csv and data/parts.csv, with freight and 20 % reserve")
            .note("The limit counts parts and leaves out workshop and work, where the cell saves. cost.plan_line adds all cells up (finding F111)"),
        least("milling.saving", "Pay and used mill that the cell saves over its own price", round(gain / wired, 2), "x", 1.0)
            .worst(format!(
                "US${:.0} of pay and US${third:.0} for the third used mill, against US${wired:.0} with its wires",
                before.f("pay_usd") - after.f("pay_usd")
            ))
            .basis("data/saving.csv: the plan of the line 60 times with faults, with three used mills and with two and the cell")
            .note("For the first line. The cell must be built before that, with the first used mill or outside"),
        most("milling.build_days", "Days to build a line with the cell and two used mills, 19 times of 20", after.f("days_p95"), "days", 30.0)
            .worst(format!("{} days with three used mills", &before["days_p95"]))
            .basis("data/saving.csv"),
    ]
}

/// Two circuits: one for the spindle, one for the rest.
pub fn supply(d: &Design, k: Work) -> Finding {
    let spindle = process(d, "use") * process(d, "spindle_W") / 0.85;
    let rest = 450.0 + 300.0 + 90.0 + 60.0 + 9.0 * 25.0; // suction, air, water cooler, control, motors
    most(
        &format!("{}.power", k.area),
        "Power on the busier of the two circuits of the mill",
        spindle.max(rest),
        "W",
        2944.0,
    )
    .worst(format!("spindle {spindle:.0} W, suction, air and motors {rest:.0} W"))
    .basis("16 A at 230 V, used to 80 %")
    .note("Its heat is in physics.room")
}

/// The cut pushes the cutter one way and the table the other, so it stays inside the frame. What reaches the floor is the push of the masses
/// that start and stop: half of the slab's own spring, a plate on a bed of springs.
fn floor(c: &Cell, d: &Design) -> Finding {
    let p = |n: &str| process(d, n);
    let mut push = Worst::most();
    for r in d
        .rows("Mill/data/axes.csv")
        .iter()
        .filter(|r| !r["motor"].is_empty() && &r["motor"] != "none" && &r["kind"] == "slide")
    {
        let kg = c.load(&r["axis"]) + if ["Y", "Lift"].contains(&&r["axis"]) { 20.0 } else { 0.0 };
        let n = kg * r.f("accel") / 1000.0;
        push.see(n, format!("{} with {kg:.0} kg at {:.1} m/s²", &r["axis"], r.f("accel") / 1000.0));
    }
    let (bed, thick) = (p("soil_MN_m3") * 1e6, p("floor_mm") / 1000.0);
    let stiff = p("floor_GPa") * 1e9 * thick.powi(3) / (12.0 * (1.0 - 0.2 * 0.2));
    let long = (stiff / bed).powf(0.25); // m, over which the slab spreads a load
    // a push starts suddenly, so the slab swings to twice its rest place
    let um = 2.0 * push.v / (8.0 * bed * long * long) * 1e6;
    most("milling.floor", "How far the floor moves under the mill when its heaviest axis starts", um, "µm", p("floor_um"))
        .worst(format!("{:.0} N, {}", push.v, push.at))
        .basis("Westergaard's plate on a bed of springs, load at one point, twice for a sudden push. Slab and soil of inputs/process.csv, assumed")
        .note(format!("A paste printer {long:.1} m away or more feels less than half of it. Noise, and the floor of a real building: NO DATA until the first cell stands there"))
}

// --- the programs themselves

/// What a program leaves of a block, seen from above, and what it did wrong.
pub struct Cutting {
    pub block: [f64; 3],
    pub deep: Vec<f64>,
    pub wide: usize,
    pub grid: f64,
    pub faults: Vec<String>,
    pub seconds: f64,
    pub hops: f64, // mm of fast moves, counted in `seconds` with 200 mm/s
    pub loads: Vec<Load>,
}

/// About one radius of the way of a cutter through the metal.
pub struct Load {
    pub cutter: String,
    pub way: f64,
    pub wide: f64,  // share of the diameter
    pub deep: f64,  // mm in this pass
    pub wall: bool, // it cuts along a wall that stays
}

/// Plays a program on a block. depth: largest pass in mm that a cutter may take, by its name in the program.
/// fine: a pass counts as too deep only where two cells beside each other say so.
/// end: the same program played before. With it each load knows whether it touches a wall that stays.
pub fn play(text: &str, grid: f64, depth: &dyn Fn(&str) -> Option<f64>, end: Option<&Cutting>, fine: bool) -> Cutting {
    let size = re(r"BLOCK ([\d.]+) X ([\d.]+) X ([\d.]+)\)").captures(text).expect("size of the block");
    let size = [1, 2, 3].map(|i| num(&size[i]));
    let block = [size[0], size[1], size[2]];
    let (nx, ny) = ((block[0] / grid).ceil() as usize, (block[1] / grid).ceil() as usize);
    let mut deep = vec![0.0f64; nx * ny];
    let mut tools: HashMap<String, (f64, String)> = HashMap::new();
    let (mut radius, mut most_, mut name) = (0.0, None, String::new());
    let mut at = [-20.0, -20.0, 50.0];
    let (mut fast, mut rate, mut seconds, mut hops) = (true, 1.0, 0.0, 0.0);
    let mut faults: Vec<String> = vec![];
    let mut thick: BTreeMap<String, HashMap<(usize, usize), f64>> = BTreeMap::new(); // cells where a pass is too deep, for each cutter
    let mut loads: Vec<Load> = vec![];
    let mut now = (0.0, 0.0, 0.0f64, false); // way, metal, deepest pass, wall
    for line in text.lines() {
        // a tool, and not a title that begins with a T
        if let Some(c) = line.strip_prefix("(T").filter(|c| c.starts_with(|q: char| q.is_ascii_digit())) {
            let w: Vec<&str> = c.trim_end_matches(')').split_whitespace().collect();
            tools.insert(w[0].into(), (num(w[2]), w.last().unwrap().to_string()));
            continue;
        }
        if line.starts_with('(') || line.starts_with("G91") {
            continue;
        }
        let words: Vec<(char, f64)> = line
            .split_whitespace()
            .filter(|w| w.len() > 1)
            .map(|w| (w.chars().next().unwrap(), num(&w[1..])))
            .collect();
        let mut to = at;
        let mut moved = false;
        for (k, v) in &words {
            match k {
                'T' => {
                    let t = &tools[&format!("{v}")];
                    (radius, most_, name) = (t.0 / 2.0, depth(&t.1), t.1.clone());
                }
                'G' if *v == 0.0 => fast = true,
                'G' if *v == 1.0 => fast = false,
                'F' => rate = *v,
                'X'..='Z' => {
                    to[(*k as u8 - b'X') as usize] = *v;
                    moved = true;
                }
                _ => {}
            }
        }
        if !moved {
            continue;
        }
        let whole = (0..3).map(|i| (to[i] - at[i]).powi(2)).sum::<f64>().sqrt();
        seconds += if fast { whole / 200.0 } else { whole / rate * 60.0 };
        hops += if fast { whole } else { 0.0 };
        // a long cut in pieces of one radius, or air at its ends would make it look narrow
        let pieces =
            if !fast && to[2] == at[2] && to[2] < 0.0 { (whole / radius).floor().max(1.0) as usize } else { 1 };
        let (from, end_) = (at, to);
        for piece in 1..=pieces {
            let to = [0, 1, 2].map(|i| from[i] + (end_[i] - from[i]) * piece as f64 / pieces as f64);
            let way = whole / pieces as f64;
            let level = !fast && end_[2] == from[2] && end_[2] < 0.0;
            if now.0 > 0.0 && (!level || now.0 >= radius) {
                if now.1 > 0.0 {
                    let wide = (now.1 / now.0 / now.2 / (2.0 * radius)).min(1.0);
                    loads.push(Load { cutter: name.clone(), way: now.0, wide, deep: now.2, wall: now.3 });
                }
                now = (0.0, 0.0, 0.0, false);
            }
            if level {
                now.0 += way;
            }
            if at[2].min(to[2]) < 0.0 {
                let see = radius + 2.0 * grid; // and what stands beside the cutter
                let lo = |i: usize| (((at[i].min(to[i]) - see) / grid).floor().max(0.0)) as usize;
                let hi = |i: usize, n: usize| (((at[i].max(to[i]) + see) / grid).ceil().max(0.0) as usize).min(n);
                let (dx, dy) = (to[0] - at[0], to[1] - at[1]);
                let q = dx * dx + dy * dy;
                let (j0, j1) = (lo(1), hi(1, ny));
                for i in lo(0)..hi(0, nx) {
                    let gx = (i as f64 + 0.5) * grid - at[0];
                    // of a slanting way only the cells beside it
                    let (j0, j1) = if dx.abs() > 1e-6 {
                        let (mid, half) = (at[1] + gx * dy / dx, see * q.sqrt() / dx.abs() + grid);
                        let j = |y: f64| (y / grid).clamp(0.0, ny as f64) as usize;
                        (j0.max(j(mid - half)), j1.min(j(mid + half) + 1))
                    } else {
                        (j0, j1)
                    };
                    for j in j0..j1 {
                        let gy = (j as f64 + 0.5) * grid - at[1];
                        let t = if q > 0.0 { ((gx * dx + gy * dy) / q).clamp(0.0, 1.0) } else { 0.0 };
                        let off = (gx - t * dx).powi(2) + (gy - t * dy).powi(2);
                        if off > radius * radius {
                            // metal beside the cutter that is never cut away
                            let near = off < (radius + 1.5 * grid).powi(2) && t > 0.0 && t < 1.0;
                            now.3 |= level && near && end.is_some_and(|e| e.deep[i * ny + j] < -to[2] - 0.05);
                            continue;
                        }
                        let z = if q > 0.0 { -(at[2] + (to[2] - at[2]) * t) } else { -at[2].min(to[2]) };
                        let cell = &mut deep[i * ny + j];
                        let step = z - *cell;
                        if step > 0.02 {
                            if level {
                                now.1 += step * grid * grid;
                                now.2 = now.2.max(step);
                            }
                            // 0.12 mm: what this grid cannot see
                            if fast && off < (radius - 0.12).max(0.0).powi(2) {
                                faults.push(format!("{name}: fast move into the metal"));
                            }
                            // the edge of the grid may belong to a step beside it
                            if off < (radius - 1.5 * grid).max(0.0).powi(2) && most_.is_some_and(|m| step > m + 0.02) {
                                thick.entry(name.clone()).or_default().insert((i, j), step);
                            }
                        }
                        *cell = cell.max(z);
                    }
                }
            }
            at = to;
        }
        at = end_;
    }
    for (name, cells) in &thick {
        // fine: a foil of a single cell breaks off before it can push the cutter
        let real = |i: usize, j: usize| {
            !fine || [(i + 1, j), (i, j + 1), (i + 1, j + 1)].iter().all(|c| cells.contains_key(c))
        };
        let most = cells.iter().filter(|((i, j), _)| real(*i, *j)).map(|(_, s)| *s).fold(0.0, f64::max);
        if most > 0.0 {
            faults.push(format!("{name}: {most:.2} mm in one pass"));
        }
    }
    faults.sort();
    faults.dedup();
    Cutting { block, deep, wide: ny, grid, faults, seconds, hops, loads }
}

/// Cells away from walls where two programs differ by more than 0.1 mm: too deep, and metal that stays, in mm3.
pub fn differ(old: &Cutting, new: &Cutting) -> (f64, f64) {
    let (mut over, mut left) = (0.0, 0.0);
    let (ny, nx) = (old.wide, old.deep.len() / old.wide);
    for i in 0..nx {
        for j in 0..ny {
            let v = old.deep[i * ny + j];
            let wall = [(1i64, 0i64), (-1, 0), (0, 1), (0, -1)].iter().any(|(a, b)| {
                let (k, l) = (i as i64 + a, j as i64 + b);
                k >= 0
                    && l >= 0
                    && k < nx as i64
                    && l < ny as i64
                    && (old.deep[k as usize * ny + l as usize] - v).abs() > 0.05
            });
            let by = new.deep[i * ny + j] - v;
            if !wall && by > 0.1 {
                over += by * old.grid * old.grid;
            } else if !wall && by < -0.1 {
                left -= by * old.grid * old.grid;
            }
        }
    }
    (over, left)
}

/// Plays the converted programs of a mill, in `proof`, beside the programs that they come from, and saves what it saw.
/// The programs themselves are not in the repository (finding F04). The numbers here cannot be run on a machine.
pub fn prove(d: &Design, folder: &str) {
    let file = |name: &str| format!("{folder}/{name}");
    let (table, work) = (d.rows(&file("data/depths.csv")), d.rows(&file("data/work.csv")));
    let fast = d.rows(&file("inputs/process.csv")).iter().find(|r| &r["name"] == "fast").expect("fast").f("value");
    let mut names: Vec<String> = list(&d.path(&file("proof"))).into_iter().filter(|n| n.ends_with(".nc")).collect();
    names.sort(); // the table keeps this order
    assert!(!names.is_empty(), "no programs: python design/{folder}/src/work.py");
    type Loads = BTreeMap<(String, String, u32, u32, bool), f64>;
    let next = std::sync::atomic::AtomicUsize::new(0);
    // the longest first, so that nobody waits for them at the end
    let mut order: Vec<usize> = (0..names.len()).collect();
    let size = |n: &str| std::fs::metadata(d.path(&file("proof")).join(n)).map_or(0, |m| m.len());
    order.sort_by_cached_key(|i| std::cmp::Reverse(size(&names[*i])));
    let one = |n: &String| -> (String, Loads) {
        let row = work.iter().find(|r| r["program"].ends_with(&format!("/{n}"))).expect("a row of work.csv");
        let deepest = |t: &str| {
            let r = table.iter().find(|r| &r["cutter"] == t && r["metal"] == row["metal"])?;
            Some(RESERVE * r.f("d3")) // the thinnest cut may be the deepest
        };
        let long = row.f("x").max(row.f("y"));
        let grid = if long > 800.0 {
            0.4
        } else if long > 200.0 {
            0.25
        } else {
            0.15
        };
        let text = d.text(&file(&format!("proof/{n}")));
        // A program that takes a layer off first, leaves metal below or leaves out what the other side has cut has no equal in the line.
        // Its loads count here all the same, and outlineproof.py --new judges its shape
        let own = n.contains("_f_") || row.f("face") > 0.0 || row.f("extra") > 0.0 || text.contains("(AFTER ");
        let old = (!own).then(|| play(&d.text(&format!("Outlines/{n}")), grid, &|_| None, None, false));
        let new = play(&text, grid, &deepest, None, false);
        let mut new = play(&text, grid, &deepest, Some(&new), false);
        if !new.faults.is_empty() {
            new.faults = play(&text, if grid > 0.2 { 0.1 } else { 0.05 }, &deepest, None, true).faults; // a closer look
        }
        let line = old.map_or(String::new(), |old| {
            let (over, left) = differ(&old, &new);
            let cut: f64 = old.deep.iter().sum::<f64>() * grid * grid;
            format!(
                "{},{},{:.0},{over:.1},{left:.1},{:.0},{},{}\n",
                &row["program"],
                &row["metal"],
                cut,
                new.seconds + new.hops / fast - new.hops / 200.0,
                &row["seconds"],
                new.faults.join(" and ")
            )
        });
        let mut loads = Loads::new();
        for l in &new.loads {
            let key = (
                l.cutter.clone(),
                row["metal"].to_string(),
                (l.wide * 50.0).round() as u32,
                (l.deep * 100.0).round() as u32,
                l.wall,
            );
            *loads.entry(key).or_default() += l.way;
        }
        (line, loads)
    };
    let mut got: Vec<(usize, (String, Loads))> = std::thread::scope(|s| {
        let run: Vec<_> = (0..14)
            .map(|_| {
                s.spawn(|| {
                    let mut mine = vec![];
                    loop {
                        let i = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        let Some(&i) = order.get(i) else { return mine };
                        mine.push((i, one(&names[i])));
                    }
                })
            })
            .collect();
        run.into_iter().flat_map(|r| r.join().unwrap()).collect()
    });
    got.sort_by_key(|g| g.0);
    let mut lines = String::from("program,metal,cut_mm3,over_mm3,left_mm3,played_s,plan_s,faults\n");
    let mut all = Loads::new();
    let judged = got.iter().filter(|g| !g.1.0.is_empty()).count();
    for (_, (line, loads)) in got {
        lines += &line;
        loads.into_iter().for_each(|(k, way)| *all.entry(k).or_default() += way);
    }
    std::fs::write(d.path(&file("data/proof.csv")), lines).expect("proof.csv");
    let mut text = String::from("cutter,metal,wide,deep,wall,way_mm\n");
    for ((cutter, metal, wide, deep, wall), way) in &all {
        text += &format!(
            "{cutter},{metal},{:.2},{:.2},{},{way:.1}\n",
            *wide as f64 / 50.0,
            *deep as f64 / 100.0,
            *wall as u8
        );
    }
    std::fs::write(d.path(&file("data/loads.csv")), text).expect("loads.csv");
    println!("{} programs played, {judged} of them judged, {} kinds of load", names.len(), all.len());
}

/// What `prove` saw: same shape, no pass too deep, no fast move into the metal, no cutter overloaded.
pub fn programs(d: &Design, k: Work) -> Vec<Finding> {
    let id = |what: &str| format!("{}.{what}", k.area);
    let table = k.rows(d, "depths");
    let work = k.rows(d, "work");
    let metals = d.rows("Mill/inputs/metals.csv");
    let cutters = mills_of(d, k.folder);
    let (off_mm, most_mpa) = (process(d, "off_mm"), process(d, "cutter_MPa"));
    let mut bad = vec![];
    let (mut over, mut left, mut time) = (Worst::most(), Worst::most(), Worst::most());
    let proof = k.rows(d, "proof");
    // every program that the plan puts on a pallet and that mills an outline
    let kinds: HashMap<&str, &str> = work.iter().map(|r| (&r["program"], &r["kind"])).collect();
    let pallets = k.rows(d, k.plan);
    let used: std::collections::BTreeSet<&str> = pallets
        .iter()
        .flat_map(|r| r["programs"].split(['|', '+']).map(|q| q.split('@').next().unwrap()))
        .filter(|n| kinds.get(n) == Some(&"outline"))
        .collect();
    let played: HashMap<&str, &Row> = proof.iter().map(|r| (&r["program"], r)).collect();
    for n in &used {
        let Some(r) = played.get(n) else {
            bad.push(format!("{n} was never played"));
            continue;
        };
        if !r["faults"].is_empty() {
            bad.push(format!("{n}: {}", &r["faults"]));
        }
        let row = work.iter().find(|w| &w["program"] == *n);
        let now = row.map_or(f64::NAN, |w| w.f("seconds"));
        // each cutter comes down from 50 to 10 mm over the blank and goes up again. The plan counts that in change_s, and not in the program
        let change = row.map_or(0.0, |w| w["cutters"].split(' ').count() as f64) * 2.0 * 40.0 / process(d, "fast");
        let same = (now / r.f("plan_s") - 1.0).abs() < 0.01; // false too if the program is gone
        if !same {
            bad.push(format!("{n} was planned again after the proof"));
        }
        over.see(r.f("over_mm3"), *n);
        // less than 20 mm3 may stay, as in plan.py
        left.see(if r.f("left_mm3") > 20.0 { r.f("left_mm3") / r.f("cut_mm3") } else { 0.0 }, *n);
        time.see((r.f("played_s") - change) / now, *n);
    }
    // loads of each cutter in each metal
    let loads = k.rows(d, "loads");
    let (mut calm, mut aside, mut bend) = (Worst::most(), Worst::most(), Worst::most());
    for t in &cutters {
        for m in metals.iter() {
            let Some(r) = table.iter().find(|r| r["cutter"] == *t.id && r["metal"] == m["metal"]) else { continue };
            let own: Vec<&Row> = loads.iter().filter(|l| l["cutter"] == *t.id && l["metal"] == m["metal"]).collect();
            let side = (1.0 + (m.f("radial") * t.lead.to_radians().sin()).powi(2)).sqrt();
            let force = |l: &Row| side * tooth_force(t, m, r, l.f("wide"), l.f("deep")).0;
            let depth = |l: &Row| {
                let w = [0.03, 0.1, 0.2, 0.35, 0.6, 0.8, 1.0];
                let v = ["d3", "d10", "d20", "d35", "d60", "d80", "d100"].map(|k| r.f(k));
                let wide = l.f("wide");
                let i = (1..6).find(|i| wide <= w[*i]).unwrap_or(6);
                l.f("deep") / (v[i - 1] + (v[i] - v[i - 1]) * ((wide - w[i - 1]) / (w[i] - w[i - 1])).clamp(0.0, 1.0))
            };
            let push = |l: &Row| force(l) / r.f("tip") / 1000.0 / if &l["wall"] == "1" { off_mm } else { 3.0 * off_mm };
            let bends = |l: &Row| force(l) * t.reach.min(t.edge + 4.0) / (PI * (0.8 * t.dia).powi(3) / 32.0);
            let all: f64 = own.iter().map(|l| l.f("way_mm")).sum();
            let see = |worst: &mut Worst, f: &dyn Fn(&Row) -> f64| {
                // the hardest value once the hardest 2 % of the way are left out: corners, where the cutter turns into the metal
                let mut v: Vec<(f64, &&Row)> = own.iter().map(|l| (f(l), l)).collect();
                v.sort_by(|a, b| b.0.total_cmp(&a.0));
                let mut rest = 0.02 * all;
                for (x, l) in v {
                    rest -= l.f("way_mm");
                    if rest <= 0.0 {
                        worst.see(
                            x,
                            format!(
                                "{} in {}, {:.0} % wide, {} mm deep",
                                t.id,
                                &m["metal"],
                                100.0 * l.f("wide"),
                                &l["deep"]
                            ),
                        );
                        return;
                    }
                }
            };
            see(&mut calm, &depth);
            see(&mut aside, &push);
            see(&mut bend, &bends);
        }
    }
    let wrong = work.iter().filter(|r| r.f("over_mm3") > 5.0).map(|r| r["program"].to_string()).collect::<Vec<_>>();
    let many = used.len();
    vec![
        none(&id("programs"), "Faults in converted programs", "faults", &bad, 4)
            .basis(format!("all {many} outline programs of the plan, cut by a reader of its own on a grid of 0.15 or 0.25 mm, places in doubt on 0.05 or 0.1 mm: fast moves into metal, passes deeper than the limit. Foils thinner than that do not count"))
            .note("The programs are held back (finding F04), data/proof.csv keeps the result. To play them again: verify mill proof"),
        most(&id("same_shape"), "Metal that a converted program takes too much", over.value(), "mm³", 5.0)
            .worst(over.at)
            .basis("old and new program cut on the same grid, cells beside a wall left out"),
        most(&id("left"), "Metal that a converted program leaves, share of what it should cut", left.value(), "x", 0.05)
            .worst(left.at)
            .basis("the same. Less than 20 mm³ does not count. The planner gives a part to the cell below 0.03"),
        most(&id("time"), "Way over feed of a converted program over its time in the plan", time.value(), "x", 1.0)
            .worst(time.at)
            .basis("the plan also counts starts, stops and corners, so it must be the longer one. Without the way of each cutter down to the blank and up again, which belongs to its change"),
        most(&id("calm"), "Depth of a pass over the depth at which chatter begins, as wide as it really is", calm.value(), "x", 1.0)
            .worst(calm.at)
            .basis("data/loads.csv, limits of data/depths.csv. 2 % of the way of each cutter, the hardest corners, left out")
            .note("The planner aims at 0.7 and looks at a whole lap. In corners the cut is wider for a moment"),
        most(&id("aside"), "How far the hardest tooth pushes the cutter aside over what is allowed", aside.value(), "x", 1.5)
            .worst(aside.at)
            .basis("the same. 0.05 mm along a wall that stays, 0.15 mm elsewhere. In corners half as much again"),
        most(&id("bending"), "Bending stress in a cutter", bend.value(), "N/mm²", most_mpa)
            .worst(bend.at)
            .basis("the same. Solid carbide, core of 0.8 of the diameter, a quarter of its strength (assumption)"),
        none(&id("too_much"), "Programs that cut into the finished part, of all converted ones", "programs", &wrong, 3)
            .basis(format!("data/work.csv: both cut on a grid by design/{}/src/work.py", k.folder)),
    ]
}

/// Do the clamps or the vice hold every blank on the bed, or does it tip or slide under the hardest cut?
pub fn hold(d: &Design, k: Work) -> Finding {
    let p = |n: &str| process(d, n);
    let (table, metals, cutters) = (k.rows(d, "depths"), d.rows("Mill/inputs/metals.csv"), mills_of(d, k.folder));
    let mut force: HashMap<(String, String), f64> = HashMap::new();
    for t in &cutters {
        for m in metals.iter() {
            let Some(r) = table.iter().find(|r| r["cutter"] == *t.id && r["metal"] == m["metal"]) else { continue };
            let side = (1.0 + (m.f("radial") * t.lead.to_radians().sin()).powi(2)).sqrt();
            let mut most = 0.0f64;
            for (w, name) in
                [(1.0, "d100"), (0.8, "d80"), (0.6, "d60"), (0.35, "d35"), (0.2, "d20"), (0.1, "d10"), (0.03, "d3")]
            {
                let off = if t.feed || w > 0.1 { 3.0 * p("off_mm") } else { p("off_mm") };
                let (f, _) = tooth_force(t, m, r, w, 1.0);
                let deep = (RESERVE * r.f(name)).min(off * r.f("tip") * 1000.0 / (f * side)).min(10.0);
                most = most.max(f * side * deep * if w > 0.5 { 2.0 } else { 1.0 });
            }
            force.insert((t.id.clone(), m["metal"].into()), most);
        }
    }
    let work = k.rows(d, "work");
    let by: HashMap<&str, &Row> = work.iter().map(|r| (&r["program"], r)).collect();
    let own = d.rows(&format!("{}/inputs/process.csv", k.folder));
    let mut low = Worst::least();
    for r in k.rows(d, k.plan).iter() {
        for q in r["programs"].split('|') {
            let name = q.split('@').next().unwrap();
            let Some(w) = by.get(name).filter(|w| &w["kind"] == "outline") else { continue };
            let (a, b, z) = (w.f("x").max(w.f("y")), w.f("x").min(w.f("y")), w.f("z"));
            // in a vice: one pair of jaws, and the blank stands on a step in them
            let vice = w.get("held") == Some("vice");
            let own = |n: &str| own.iter().find(|r| &r["name"] == n).expect("a value of clamps or vice").f("value");
            let (press, high) = if vice {
                (own("vice_N"), own("vice_mm"))
            } else {
                (own("clamp_N") * ((a + p("gap")) / own("clamp_each")).floor().max(1.0), own("clamp_mm"))
            };
            for c in w["cutters"].split_whitespace().filter_map(|c| c.split(':').next()) {
                let Some(t) = cutters.iter().find(|t| t.id == c) else { continue };
                // the longer cutters begin where the next shorter one ends
                let above = cutters
                    .iter()
                    .filter(|o| o.dia == t.dia && o.reach < t.reach - 1.0)
                    .map(|o| o.reach)
                    .fold(0.0, f64::max);
                let f = force[&(t.id.clone(), w["metal"].to_string())];
                let lever = (z - above).max(4.0);
                // friction on both sides, and the height of the clamp, hold the blank down
                let tip = press * (p("clamp_mu") * b + high / 2.0) / (f * lever);
                let slide = press * 2.0 * p("clamp_mu") / f;
                low.see(tip.min(slide), format!("{name} with {c}, {b:.0} mm wide and {z:.0} mm high, {f:.0} N"));
            }
        }
    }
    least(
        &format!("{}.hold", k.area),
        "Hold of the clamps on a pallet over the hardest cut at the top of a blank",
        low.value(),
        "x",
        1.99,
    )
    .worst(low.at)
    .basis("wedge clamps of M4 at 4,000 N (makers name 6,600 N), one for each 40 mm of length, friction 0.2, 5 mm high")
    .note("Calculated only. F04 says what happens if a blank comes loose. Trial P16 pulls on clamped blanks")
}

pub fn run(d: &Design) -> Vec<Finding> {
    let c = Cell::of(d, "Mill");
    let mut out = forces(d);
    out.push(drives(&c, d));
    out.push(handling(&c, d));
    out.push(accuracy(d));
    out.extend(pallets(d));
    out.push(supply(d, CELL));
    out.push(floor(&c, d));
    out.extend(programs(d, CELL));
    out.extend(super::pallet::run(d));
    out.extend(price(d));
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_cone_is_pushed_out_by_the_slope_of_its_seat() {
        // 450 N, 48 mm below the nose, cone of 35 mm. By hand: levers of 77.17 and 53.83 mm over 23.33 mm
        // give 1,488 N in front and 1,038 N behind. Their sum times 7/48 is 368 N
        assert!((wedges(450.0, 48.0, 35.0) - 368.4).abs() < 0.5);
        assert!(wedges(450.0, 80.0, 35.0) > wedges(450.0, 48.0, 35.0));
        assert!(wedges(450.0, 48.0, 17.0) > wedges(450.0, 48.0, 35.0));
    }

    const SLOT: &str = "(TEST BLOCK 7)\n(OUTLINE, BLOCK 40 X 20 X 10)\n(T1 MILL 10 E10)\nT1 M6\nS9000 M3\nG0 G54 X-20. Y-20.\nG43 H1 Z10. M8\nG0 X-6. Y10.\nG0 Z-2.\nG1 X46. Y10. F600\nG0 Z5.\nM30\n";

    #[test]
    fn a_slot_is_as_wide_as_the_cutter_and_as_deep_as_the_program_says() {
        let c = play(SLOT, 0.25, &|_| Some(2.0), None, false);
        let metal: f64 = c.deep.iter().sum::<f64>() * 0.25 * 0.25;
        assert!((metal / (40.0 * 10.0 * 2.0) - 1.0).abs() < 0.03, "{metal}");
        assert!(c.faults.is_empty(), "{:?}", c.faults);
        assert_eq!(play(SLOT, 0.25, &|_| Some(1.5), None, false).faults.len(), 1);
        // seen closer, a slot is still too deep. A foil of one cell is not
        assert_eq!(play(SLOT, 0.25, &|_| Some(1.5), None, true).faults.len(), 1);
        let foil = SLOT.replace("G1 X46. Y10. F600\n", "G1 X46. Y10. F600\nG0 Z5.\nG0 X-6. Y20.125\nG0 Z-2.\nG1 X46. Y20.125 F600\nG0 Z5.\nG0 X-6. Y10.1\nG0 Z-4.\nG1 X46. Y10.1 F600\n");
        let deep = |fine| play(&foil, 0.25, &|_| Some(3.0), None, fine).faults;
        assert!(deep(true).is_empty(), "{:?}", deep(true));
        let l = play(SLOT, 0.25, &|_| None, Some(&c), false).loads;
        let inside = &l[2..l.len() - 2];
        assert!(
            inside.len() > 3 && inside.iter().all(|l| l.wide > 0.9 && (l.deep - 2.0).abs() < 1e-9 && l.wall),
            "{:?}",
            inside.iter().map(|l| (l.way, l.wide, l.deep, l.wall)).collect::<Vec<_>>()
        );
    }

    #[test]
    fn a_fast_move_into_the_metal_is_a_fault_and_a_deeper_program_takes_too_much() {
        assert_eq!(
            play(&SLOT.replace("G1 X46. Y10. F600", "G0 X46. Y10."), 0.25, &|_| None, None, false).faults.len(),
            1
        );
        let (a, b) = (
            play(SLOT, 0.25, &|_| None, None, false),
            play(&SLOT.replace("Z-2.", "Z-3."), 0.25, &|_| None, None, false),
        );
        assert!(differ(&a, &b).0 > 300.0 && differ(&b, &a).1 > 300.0);
    }
}
