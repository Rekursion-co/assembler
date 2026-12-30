//! The long mill of design/LongMill: the head of the mill cell on a bridge over a bed of 2.4 m.

use std::f64::consts::PI;

use super::beams::{ALUMINIUM, Grid, MINERAL, P3, STEEL, Section};
use super::chatter::{Cutter, Frame, Guess, HOLDER, Head, Machine, Stand, along, beam_tube, pressed, spring};
use super::milling::{Work, hardest, hold, process, programs, supply, wedges};
use super::motorcell::{Cell, margins, shapes};
use crate::judge::{Finding, Status, Worst, least, most, none, round};
use crate::table::{Design, Row, numbers};
use std::collections::{BTreeMap, HashMap};

const CELL: &str = "LongMill";
const PLAN: Work = Work { folder: CELL, area: "long_milling", plan: "loads_of_the_bed" };
pub const LONG: Machine = Machine { folder: CELL, area: "long_chatter", frame, stands, least: 2.0 };
const PLANE: f64 = 768.0; // lower side of a blank above the floor
const HIGH: f64 = 120.0; // highest blank
const NUT25: f64 = 150e6; // N/m, ball nut 2525 (assumption: that of the 1610 with its larger balls)
const PAIR17: f64 = 80e6; // two angular contact bearings 7203, along (assumption)

/// Middle and both ends of beam and bed, low and high. y: way of the bridge from where it is drawn.
fn stands(t: &Cutter) -> Vec<Stand> {
    let low = (PLANE + 1.0 + HOLDER + t.out).max(841.0);
    let high = (PLANE + HIGH + HOLDER + t.out - t.reach * 0.2).clamp(low, 1017.0);
    vec![
        Stand { x: 0.0, nose: low, y: 60.0 },
        Stand { x: -250.0, nose: high, y: 1200.0 },
        Stand { x: 290.0, nose: low, y: -1150.0 },
    ]
}

/// The bridge on its two rails, both ball screws, the filled side beams on their posts, and the table between them.
fn frame(c: &Cell, s: Stand, t: &Cutter, guess: &Guess) -> Frame {
    let q = guess.soft;
    let m = |v: P3| v.map(|x| x / 1000.0);
    let k6 = |x: f64, y: f64, z: f64| [x * q, y * q, z * q, 0.0, 0.0, 0.0];
    let mid = |n: &str| c.middle(n);
    let far = |n: &str| [mid(n)[0], mid(n)[1] + s.y, mid(n)[2]];
    let mut at: Vec<P3> = vec![];
    let mut node = |p: P3| {
        at.push(m(p));
        at.len() - 1
    };
    let spindle = mid("Spindle nut")[1] + s.y;
    let (feet, legs) = (["Foot left", "Foot right"], ["Leg left", "Leg right"]);
    let blocks = [["Y block", "Y block 2"], ["Y block 3", "Y block 4"]];
    let posts: Vec<P3> =
        (0..10).map(|i| mid(&if i == 0 { "Post".into() } else { format!("Post {}", i + 1) })).collect();
    // side beams: a node over each post, below each block and beside the cutter
    let mut sides: Vec<Vec<(f64, usize)>> = vec![];
    for (i, name) in ["Side beam left", "Side beam right"].iter().enumerate() {
        let b = mid(name);
        let mut y: Vec<f64> = posts.iter().filter(|p| (p[0] - b[0]).abs() < 5.0).map(|p| p[1]).collect();
        y.extend(blocks[i].map(|n| far(n)[1]));
        y.push(spindle);
        y.sort_by(f64::total_cmp);
        y.dedup_by(|b, a| *b - *a < 15.0);
        sides.push(y.iter().map(|y| (*y, node([b[0], *y, b[2]]))).collect());
    }
    let on = |i: usize, y: f64| sides[i].iter().min_by(|a, b| (a.0 - y).abs().total_cmp(&(b.0 - y).abs())).unwrap().1;
    // feet: a plate with a rib from the front block to the leg and on to the rear block
    let foot: Vec<[usize; 3]> = (0..2)
        .map(|i| {
            let (x, z) = (far(legs[i])[0], mid(feet[i])[2]);
            [far(blocks[i][0])[1], far(legs[i])[1], far(blocks[i][1])[1]].map(|y| node([x, y, z]))
        })
        .collect();
    let beam = far("Beam");
    let low = c.bounds("Beam").0[2];
    let head: Vec<usize> = legs.iter().map(|l| node([far(l)[0], far(l)[1], low])).collect();
    let span: Vec<usize> =
        [mid(legs[0])[0], s.x, mid(legs[1])[0]].iter().map(|x| node([*x, beam[1], beam[2]])).collect();
    let own = Head::nodes(c, s, t, s.y, &mut node);
    // table: two tubes and the plate over them carry the blank beside the cutter
    let tube = mid("Table tube")[2];
    let inner = [c.bounds("Side beam left").1[0], c.bounds("Side beam right").0[0]];
    let table: Vec<usize> = [inner[0], s.x, inner[1]].iter().map(|x| node([*x, spindle, tube])).collect();

    let mut g = Grid::new(at);
    let (ux, uz) = ([1.0, 0.0, 0.0], [0.0, 0.0, 1.0]);
    let filled = Section::tube(STEEL, 0.1, 0.2, 0.01).with(Section::bar(MINERAL, 0.08, 0.18));
    g.tag = "side beams";
    for side in &sides {
        side.windows(2).for_each(|w| g.beam(w[0].1, w[1].1, &filled, uz));
    }
    g.tag = "posts";
    // a post of 456 mm: bent between beam and lower frame, and its foot on the floor as in the mill cell
    let lean = 1.0 / (1.0 / 76e6 + 1.0 / 30e6);
    for p in &posts {
        let i = (p[0] > 0.0) as usize;
        let n = on(i, p[1]);
        let k = [lean * q, lean * q, 90e6 * q, 2e6 * q, 2e6 * q, 1e5];
        g.spring(None, n, g.at[n], k);
    }
    g.tag = "Y blocks";
    for i in 0..2 {
        for (k, n) in blocks[i].iter().enumerate() {
            let p = far(n);
            g.spring(Some(on(i, p[1])), foot[i][2 * k], m(p), k6(spring::RAIL20.1, 0.0, spring::RAIL20.0));
        }
    }
    g.tag = "Y screws";
    let core = STEEL.0 * PI / 4.0 * 0.0215f64.powi(2);
    for (i, (nut, bearing)) in [("Y nut left", "Y bearing"), ("Y nut right", "Y bearing 3")].iter().enumerate() {
        let p = far(nut);
        let long = (p[1] - mid(bearing)[1]) / 1000.0;
        g.spring(Some(on(i, p[1])), foot[i][1], m(p), k6(0.0, along(core, long, &[NUT25, PAIR17]), 0.0));
    }
    g.tag = "feet of the bridge";
    // plate 110 x 25 with a rib of 12 x 65 on it: a bar of the same width that bends as little, 1.65e-6 m4
    let ribbed = Section::bar(STEEL, 0.11, (12.0 * 1.65e-6f64 / 0.11).cbrt());
    for f in &foot {
        g.beam(f[0], f[1], &ribbed, uz);
        g.beam(f[1], f[2], &Section::bar(STEEL, 0.11, 0.025), uz);
    }
    g.tag = "legs";
    let leg = Section::tube(STEEL, 0.12, 0.08, 0.008).with(Section::bar(MINERAL, 0.104, 0.064));
    for i in 0..2 {
        g.beam(foot[i][1], head[i], &leg, ux);
        g.spring(Some(head[i]), span[2 * i], g.at[head[i]], pressed(q));
    }
    g.tag = "beam";
    g.beam(span[0], span[1], &beam_tube(c), uz);
    g.beam(span[1], span[2], &beam_tube(c), uz);
    own.join(&mut g, c, s, t, q, span[1], mid(legs[0])[0], s.y);
    g.tag = "table";
    let two = Section::tube(STEEL, 0.08, 0.08, 0.008);
    let top = two.with(Section::tube(STEEL, 0.08, 0.08, 0.008)).with(Section::bar(ALUMINIUM, 0.4, 0.025));
    g.beam(table[0], table[1], &top, uz);
    g.beam(table[1], table[2], &top, uz);
    g.tag = "ends of the table tubes";
    for (i, n) in [table[0], table[2]].into_iter().enumerate() {
        // eight screws M6 on two end plates of 10 mm
        g.spring(Some(on(i, spindle)), n, g.at[n], [4e8 * q, 4e8 * q, 4e8 * q, 4e5 * q, 4e5 * q, 4e5 * q]);
    }
    g.mass(table[1], m([s.x, spindle, PLANE + 30.0]), 5.0, [0.3, 0.2, 0.06]);
    own.frame(g, table[1])
}

/// A value of inputs/process.csv or inputs/angle_head.csv of the long mill, or of the mill cell if it has none of its own.
fn own(d: &Design, name: &str) -> f64 {
    let find = |file: &str| d.rows(file).iter().find(|r| &r["name"] == name).map(|r| r.f("value"));
    find("LongMill/inputs/process.csv")
        .or_else(|| find("LongMill/inputs/angle_head.csv"))
        .unwrap_or_else(|| process(d, name))
}

/// Bridge: motors, the long screws, and what happens if one side of it stops.
fn bridge(c: &Cell, d: &Design) -> Vec<Finding> {
    let (core, outer) = (21.5, 25.0); // mm, screw 2525
    let screw = c.bounds("Y screw left");
    let kg = 7850.0 * PI / 4.0 * 0.0235f64.powi(2) * (screw.1[1] - screw.0[1]) / 1000.0;
    let y = c.axes.iter().find(|a| a.name == "Y").expect("axis Y");
    let lead = y.row.f("per_turn") / 1000.0 / (2.0 * PI); // m for one radian
    let spins = kg * 0.5 * (outer / 2000.0f64).powi(2) / lead / lead; // the turning screw as a mass that moves along
    let low = margins(c, d, &|a| match a.name.as_str() {
        "X" => (300.0, 0.0, None),
        // a motor on each side: half of the bridge and one screw
        "Y" => (150.0, spins - c.load("Bridge") / 2.0, None),
        // an end mill pulls the spindle down, or a drill pushes it up against its own weight. An angle head hangs in it
        "Z" => (f64::max(250.0, own(d, "drill_N") - 2.0 * 9.81 * c.load("Z")), 1.0, None),
        "Disc" => (0.6, 0.0, Some(16.0 * 0.3 * 0.138 * 0.138)),
        _ => (0.0, 0.0, None),
    });
    // whip of the screw between its nut and the far bearing: one end held, one end resting
    let nut = c.bounds("Y nut left");
    let (front, back) = (c.bounds("Y bearing 2").1[1], c.bounds("Y end bearing").0[1]);
    let free = (back - (nut.1[1] + y.low)).max(nut.0[1] + y.high - front);
    let whip = 15.1 * core / free.powi(2) * 1e7; // rpm, textbook value for a steel screw
    let rpm = y.speed / y.row.f("per_turn") * 60.0;
    // one motor stops, the other one pushes with all it has: the four blocks hold the bridge square
    let push =
        d.rows("Motors/data/motors.csv").iter().find(|r| &r["motor"] == "M57").map_or(f64::NAN, |r| r.f("hold_Nm"))
            / lead;
    let wide = c.middle("Y nut right")[0] - c.middle("Y nut left")[0];
    let long = c.middle("Y block 2")[1] - c.middle("Y block")[1];
    let block = push * wide / long / 2.0;
    vec![
        least(
            "long_milling.axes",
            "Torque of an unlucky own motor over the hardest move of each axis",
            low.value(),
            "x",
            1.3,
        )
        .worst(low.at)
        .basis("300 N of cutting force, 550 N of a drill, turning screws, curves of design/Motors/data/motors.csv"),
        most(
            "long_milling.whip",
            "Fastest turn of the long ball screws over the speed at which they whip",
            rpm / whip,
            "x",
            0.8,
        )
        .worst(format!("{rpm:.0} of {whip:.0} rpm, {free:.0} mm free between nut and bearing"))
        .basis("steel screw with a core of 21.5 mm, one end held and one end resting"),
        most(
            "long_milling.one_side",
            "Load of a rail block if one side of the bridge stops and the other pushes on",
            block,
            "N",
            27_000.0 / 3.0,
        )
        .worst(format!("{push:.0} N of the motor, blocks {long:.0} mm apart, screws {wide:.0} mm apart"))
        .basis("own motor M57 at its holding torque. A third of the load that a block HGH20CA carries (27 kN)")
        .note("The control must also stop when the two motors differ by more than 0.2 mm"),
    ]
}

/// Times of the played moves against those of the plan.
fn handling(c: &Cell, d: &Design) -> Finding {
    let mut at = c.home();
    let mut sum: HashMap<&str, (f64, f64)> = HashMap::new();
    let mut before = String::new();
    let rows = d.rows("LongMill/data/moves.csv");
    for r in rows.iter() {
        let s = c.takes(&r["to"], &mut at) + if r["act"].is_empty() { 0.1 } else { 0.0 };
        let k = match &r["station"] {
            "change" | "measure" => "cutter",
            "rack" => "head",
            _ => {
                before = r["station"].into();
                continue;
            }
        };
        let e = sum.entry(k).or_default();
        e.0 += s;
        // one change is over when a cutter has been measured, or a head has left its fork
        let done =
            (k == "cutter" && before == "measure" && &r["station"] != "measure") || &r["what"] == "out of the fork";
        e.1 += (done || (k == "cutter" && &r["station"] == "measure" && &r["what"] == "touches it")) as u8 as f64;
        before = r["station"].into();
    }
    let across = c.takes("Disc=180", &mut c.home());
    let stop = 2.0 * own(d, "speed_up_s") + 1.0;
    let (cutter, head) = (sum["cutter"].0 / sum["cutter"].1 + across + stop, sum["head"].0 / sum["head"].1 + stop);
    // one head alone in a load: the plan adds the way to their rack and back once for each load
    let alone = own(d, "head_s") + own(d, "heads_s");
    let (a, b) = (cutter / own(d, "change_s"), head / alone);
    most(
        "long_milling.handling",
        "Played time of a change of cutter or angle head over the time in the plan",
        a.max(b),
        "x",
        1.0,
    )
    .worst(format!("cutter {cutter:.1} s of {} s, angle head {head:.1} s of {alone} s", own(d, "change_s")))
    .basis("data/moves.csv with speed and acceleration of data/axes.csv")
}

/// Push in N and torque in Nm of a drill at a feed in mm for one turn. Push: Kienzle's pressure on both lips, and the
/// blunt tip, which has no work if a smaller hole is there already.
fn drill(m: &Row, dia: f64, core: f64, turn: f64) -> (f64, f64) {
    let kc = m.f("kc") * m.f("rake") * (turn / 2.0).powf(-m.f("mc"));
    let tip = if core > 0.0 { 1.0 } else { 1.4 };
    (kc * turn * (dia - core) / 2.0 * 0.88 * tip, kc * turn * (dia * dia - core * core) / 8000.0)
}

/// The angle heads: gears, seat in the cone, bearings, pin, and whether their drills still cut at so little push.
fn heads(d: &Design) -> Vec<Finding> {
    let v = |n: &str| own(d, n);
    let (nm, push) = (v("head_Nm"), v("head_N"));
    let (module, teeth, face) = (v("module"), v("teeth"), v("face"));
    let pitch = module * teeth;
    let mean = pitch - face * std::f64::consts::FRAC_1_SQRT_2; // mm, 45 degrees
    let small = module * mean / pitch;
    let along = 2000.0 * nm / mean; // N, at the teeth
    let bend = along * v("shock") / (face * small * 0.32); // Lewis, 28 teeth of the equal spur wheel
    let spur = mean * std::f64::consts::SQRT_2;
    let touch = 189.8 * 2.5 * (along * v("shock") / (face * spur) * 2.0).sqrt();
    let teeth_ok = (bend / v("bend_limit")).max(touch / v("contact_limit"));
    let pace = PI * mean / 1000.0 * v("head_rpm") / 60.0;
    // the walls of the seat keep the cone from tipping, but their slope pushes it out, and disc springs hold it
    let tips = wedges(push, v("off_axis"), v("cone_long")) / v("pull_N");
    let pin = nm * 1000.0 / v("pin_arm") + push * 0.05; // the drill is never quite in the middle
    let shear = pin / (PI / 4.0 * v("pin_mm").powi(2));
    let mut thin = Worst::least();
    let (rows, metals) = (d.rows("LongMill/inputs/heads.csv"), d.rows("Mill/inputs/metals.csv"));
    for h in rows.iter().filter(|h| &h["kind"] == "drill" && &h["place"] != "0") {
        for m in metals.iter() {
            let dia = h.f("dia");
            let core = if &m["metal"] == "steel" && dia > 6.0 { 4.2 } else { 0.0 };
            let ok = |f: f64| {
                let (n, t) = drill(m, dia, core, f);
                n <= push && t <= nm
            };
            let f = (1..=400).map(|i| i as f64 / 1000.0).take_while(|f| ok(*f)).last().unwrap_or(0.0);
            thin.see(f, format!("{} in {}, {f:.3} mm for one turn", &h["id"], &m["metal"]));
        }
    }
    vec![
        most("long_milling.gears", "Stress in the teeth of an angle head over what they carry", teeth_ok, "x", 1.0)
            .worst(format!("foot {bend:.0} of {} N/mm², flank {touch:.0} of {} N/mm², {along:.0} N at the teeth", v("bend_limit"), v("contact_limit")))
            .basis("straight bevel gears 1:1, Lewis and Hertz with a shock factor of 1.75, inputs/angle_head.csv")
            .note("A rough calculation. The maker of the gears must confirm it"),
        most("long_milling.gear_pace", "Speed at the teeth of an angle head", round(pace, 2), "m/s", v("pitch_speed"))
            .basis("6,000 rpm, mean diameter of the teeth"),
        most("long_milling.head_seat", "Push of a drill that wedges an angle head out of its seat, over the pull of the spindle", tips, "x", 0.5)
            .worst(format!("{push:.0} N, {} mm below the nose, against {} N", v("off_axis"), v("pull_N")))
            .basis("cone 7:24, 32 mm long. The walls of the seat push back near both ends of it. Friction is left out"),
        most("long_milling.head_bearing", "Push of a drill over the load that its bearing carries at rest", push / v("bearing_static_N"), "x", 0.5)
            .basis("one angular contact bearing 71803 takes all of it (guess of its load, the maker must confirm)"),
        most("long_milling.head_pin", "Shear in the pin that keeps an angle head from turning", round(shear, 1), "N/mm²", 60.0)
            .worst(format!("{pin:.0} N")),
        least("long_milling.end_feed", "Smallest feed for one turn of a drill in an angle head", thin.value(), "mm", 0.03)
            .worst(thin.at)
            .basis("largest feed that keeps push and torque inside the limits. Below 0.03 mm a drill rubs instead of cutting (assumption)"),
    ]
}

/// Errors of a size between two milled places, against the general tolerance.
fn accuracy(d: &Design) -> Finding {
    let mut far = Worst::most();
    for (size, tolerance) in
        [(6.0, 0.1), (30.0, 0.2), (120.0, 0.3), (400.0, 0.5), (1000.0, 0.8), (2000.0, 1.2), (2400.0, 2.0)]
    {
        let parts: [f64; 6] = [
            0.052 * f64::min(size / 300.0, 1.0 + (size - 300.0).max(0.0) / 300.0), // pitch of a rolled screw C7
            size * 23.6e-6 * own(d, "warm_K") * if size > 1000.0 { 0.5 } else { 1.0 }, // the steel bed is warmer too
            2.0 * own(d, "off_mm") * 0.5,
            0.02 + 0.01,                    // diameter of the cutter, and its run-out
            0.01,                           // backlash
            0.02 * size.min(600.0) / 300.0, // corners out of square, over the width of the bed
        ];
        let sum: f64 = parts.iter().sum();
        far.see(sum / tolerance, format!("size of {size:.0} mm: {sum:.3} mm of {tolerance} mm"));
    }
    most(
        "long_milling.accuracy",
        "All errors of a milled size, added up, over the general tolerance",
        far.value(),
        "x",
        1.0,
    )
    .worst(far.at)
    .basis("ISO 2768-m. Screw C7, 5 K of warmth, 0.05 mm of push, cutter 0.02 mm, run-out 0.01 mm (assumptions)")
    .note("Rails of 3 m must lie straight within 0.05 mm. Trial P27 measures that, and holes 2 m apart")
}

/// The loads of the bed: are they possible, how long do they take, and what can both own mills make?
fn loads(c: &Cell, d: &Design) -> Vec<Finding> {
    let v = |n: &str| own(d, n);
    let (rows, work) = (d.rows("LongMill/data/loads_of_the_bed.csv"), d.rows("LongMill/data/work.csv"));
    let by: HashMap<&str, &Row> = work.iter().map(|r| (&r["program"], r)).collect();
    let mut bad = vec![];
    let mut made: BTreeMap<&str, usize> = BTreeMap::new();
    let (mut busy, mut people, mut stands_still, mut heavy, mut chips) = (0.0, 0.0, 0.0, Worst::most(), Worst::most());
    for r in rows.iter() {
        let load = format!("load {}", &r["load"]);
        let (stands, mut boxes) = (&r["stands"], Vec::<[f64; 4]>::new());
        let mut litres = 0.0;
        for q in r["programs"].split('|') {
            let (names, at) = q.split_once('@').expect("a place");
            for name in names.split('+') {
                let Some(w) = by.get(name) else {
                    bad.push(format!("{load}: {name} is not in work.csv"));
                    continue;
                };
                *made.entry(name).or_default() += 1;
                if w["metal"] != r["metal"] {
                    bad.push(format!("{load}: steel and aluminium together"));
                }
                if &w["stands"] != stands {
                    bad.push(format!("{load}: {name} does not stand like the others"));
                }
                litres += w.f("cut_mm3") / 1e6 * if &r["metal"] == "steel" { 6.0 } else { 8.0 };
                if stands == "bed" && w.f("z") > v("usual_high") && numbers(at, &[','])[1] < v("behind") - 0.6 {
                    bad.push(format!("{load}: {name} is so high that it must stand further back"));
                }
            }
            let at = numbers(at, &[',']);
            if stands == "pit" {
                continue;
            }
            // across the bed and along it. Bars whose ends are drilled leave room for two angle heads between their rows
            let end = stands == "end";
            let (wide, long) = if end { (v("width"), 2154.0) } else { (v("width_holes"), v("length_holes")) };
            // a longer bar begins at the front of the bed, and its tail stands in the hatch
            let tail = at[3] > long && at[1] < 0.6 && at[3] <= v("bar_length");
            if at[0] + at[2] > wide + 0.6 || (at[1] + at[3] > long + 0.6 && !tail) {
                bad.push(format!("{load}: {names} stands over the edge"));
            }
            let mine = [at[0], at[1], at[0] + at[2], at[1] + at[3]];
            let (gx, gy) = (v("gap") - 1.1, if end { 190.9 } else { v("gap") - 1.1 });
            if boxes
                .iter()
                .any(|o| mine[0] < o[2] + gx && o[0] < mine[2] + gx && mine[1] < o[3] + gy && o[1] < mine[3] + gy)
            {
                bad.push(format!("{load}: {names} stands too close to another blank"));
            }
            boxes.push(mine);
        }
        let tools = r["cutters"].split_whitespace().count() as f64;
        let angle = r["heads"].split_whitespace().count() as f64;
        if tools > 15.0 {
            bad.push(format!("{load}: {tools:.0} cutters for 15 places"));
        }
        let still = r.f("still_s");
        // rack and setter stand in front: for each cutter and head the bridge goes there from the farthest blank and back
        let ends: Vec<(&str, f64)> = r["programs"]
            .split('|')
            .filter_map(|q| q.split_once('@'))
            .map(|(names, at)| (names, numbers(at, &[',']).get(1..4).map_or(0.0, |n| n[0] + n[2])))
            .collect();
        let way = |mm: f64| 2.0 * mm / v("bridge_mm_s");
        let far = |tool: &str| {
            let uses = |name: &str| {
                let w = by.get(name)?;
                w["cutters"].split_whitespace().any(|c| c == tool || c.split(':').next() == Some(tool)).then_some(())
            };
            let own = ends.iter().filter(|e| e.0.split('+').any(|n| uses(n).is_some())).map(|e| e.1);
            own.fold(f64::NAN, f64::max)
        };
        let last = ends.iter().map(|e| e.1).fold(0.0, f64::max);
        let or_last = |mm: f64| if mm.is_nan() { last } else { mm };
        let mut fixed = v("change_s") + way(last);
        for tool in r["cutters"].split_whitespace() {
            fixed += v("change_s") + way(or_last(far(tool)));
        }
        for head in r["heads"].split_whitespace() {
            fixed += v("head_s") + way(or_last(far(head)) + v("head_way_mm"));
        }
        if angle > 0.0 {
            fixed += v("heads_s");
        }
        for (names, _) in &ends {
            fixed += v(match (stands, names.contains('+')) {
                ("end", true) => "probe_ends_s",
                ("end", false) => "probe_end_s",
                _ => "probe_s",
            });
        }
        busy += r.f("cut_s") + fixed + still;
        people += r.f("people_s") / 3600.0;
        stands_still += still / 3600.0;
        heavy.see(r.f("kg"), load.clone());
        chips.see(litres / (r.f("stops_for_chips") + 1.0), load);
    }
    for r in d.rows("LongMill/data/parts_in_reach.csv").iter() {
        let sides = work
            .iter()
            .filter(|w| w["part"] == r["part"] && w["program"].starts_with(&r["source"]) && w.f("seconds") > 0.0);
        for w in sides {
            let n = made.get(&w["program"]).copied().unwrap_or(0);
            // a bar longer than the bed is turned end for end
            let twice = &w["stands"] == "bed" && w.f("x").max(w.f("y")) > v("length_holes");
            let need = r.f("pieces") as usize * if twice { 2 } else { 1 };
            if n != need {
                bad.push(format!("{}: in {n} loads, needed {need}", &w["program"]));
            }
        }
    }
    let days = busy / 3600.0 / 24.0 / v("stops") * (1.0 + v("scrap"));
    // both mills together, over every part that has milling programs
    let count = |file: &str, what: &str| {
        let t = d.rows(file);
        t.iter().filter(|r| what.is_empty() || &r["result"] == what).map(|r| r.f("pieces")).sum::<f64>()
    };
    let small = count("Mill/data/reach.csv", "made in the cell");
    let tubes = work.iter().filter(|w| w["part"].starts_with("Frame_") && w["program"].ends_with(".holes"));
    let tubes = tubes.map(|w| &w["part"]).collect::<std::collections::BTreeSet<_>>().len() as f64;
    let long = count("LongMill/data/reach.csv", "made in the long mill");
    let share = (small + long) / (count("Mill/data/reach.csv", "") + tubes);
    // a person lifts out: both last plates and the tubes under them
    let kg = |n: &str| d.rows("LongMill/data/parts.csv").iter().find(|r| &r["name"] == n).expect("a part").f("kg");
    let most_kg = ["Table plate 4", "Table plate 5"]
        .map(kg)
        .into_iter()
        .fold(kg("Table tube 9") + 2.0 * kg("Tube end 19"), f64::max);
    let bins: f64 = ["Chip tray", "Chip tray 2", "Chip tray 3", "Chip tray 4"]
        .iter()
        .map(|n| {
            let (a, b) = c.bounds(n);
            (b[0] - a[0]) * (b[1] - a[1]) * (b[2] - a[2]) / 1e6
        })
        .sum();
    vec![
        none("long_milling.loads", "Loads of the bed that cannot be milled as planned", "faults", &bad, 4)
            .basis("data/loads_of_the_bed.csv: room, gaps, 15 cutters, one metal, every side of every part"),
        most("long_milling.days", "Days that the long mill needs for its share of a line", round(days, 1), "days", 26.9)
            .worst(format!("{:.0} h with everything, of it {stands_still:.0} h of standstill for loads. A person works {people:.0} h at it", busy / 3600.0))
            .basis("programs as converted, 90 % ready, 4 % scrap"),
        least("long_milling.share", "Share of the parts with holes or outlines that the mill cell and the long mill make together", round(share, 3), "x", 0.9)
            .worst(format!("{small:.0} pieces in the mill cell, {long:.0} in the long mill"))
            .basis("data/reach.csv of both. A part counts only if one mill makes all its sides"),
        most("long_milling.bed_load", "Heaviest load of the bed", heavy.value(), "kg", v("kg_most"))
            .worst(heavy.at)
            .basis("blanks before milling. What the table bears: see long_milling.sag"),
        most("long_milling.lift", "Heaviest piece that a person takes out for a tall base", round(most_kg, 1), "kg", v("lift_kg"))
            .basis("table plates 4 and 5, and a tube with its two ends. Blanks above 20 kg go in with the hoist"),
        most("long_milling.trays", "Loose chips between two emptyings over the room in the four trays", chips.value().map(|q| q / bins), "x", 0.8)
            .worst(format!("{}, trays hold {bins:.0} l", chips.at))
            .basis("chips take up 8 times the room of solid aluminium and 6 times that of steel (assumption). Suction takes part of them away")
            .note("A person empties them after each load, and in long loads as often as the plan says. Dust of aluminium with sparks of steel can burn (finding F112)"),
    ]
}

/// Sag of the table, and the time until the spindle stands still without its drive.
fn rest(c: &Cell, d: &Design) -> Vec<Finding> {
    // ten tubes share a load that covers the bed; one tube with a quarter of it in its middle is the hard case
    let tube = Section::tube(STEEL, 0.08, 0.08, 0.008);
    let v = |n: &str| own(d, n);
    let (a, b) = c.bounds("Table tube 2");
    let sag = v("kg_most") / 4.0 * 9.81 * ((b[0] - a[0]) / 1000.0).powi(3) / (48.0 * tube.eiy) * 1000.0;
    let slow = v("spindle_kgcm2") * 1e-4 * 24_000.0 * PI / 30.0 / v("spindle_drag");
    vec![
        most(
            "long_milling.sag",
            "Sag of a table tube with a quarter of the heaviest load in its middle",
            round(sag, 4),
            "mm",
            0.05,
        )
        .basis("tube 80 x 80 x 8, its whole length free, ends counted as hinges. The bed is faced by its own spindle"),
        most(
            "long_milling.lock",
            "Time until the spindle stands still without its drive, over the time that the doors stay locked",
            slow / v("lock_s"),
            "x",
            0.8,
        )
        .worst(format!("{slow:.0} s of {} s", v("lock_s")))
        .basis("rotor with holder from 24,000 rpm, friction of 0.04 Nm (assumptions). Trial P28 measures it")
        .note("Only this time is checked. The stop circuit itself is not designed (finding F113)"),
    ]
}

fn cuts(d: &Design) -> Vec<Finding> {
    let (torque, power, _, seat) = hardest(d, PLAN);
    vec![
        most(
            "long_milling.torque",
            "Torque of the hardest cut over the torque of the spindle",
            torque.value(),
            "x",
            0.8,
        )
        .worst(torque.at)
        .basis("depths of data/depths.csv, Mill/inputs/metals.csv, 0.88 Nm from offers for spindles of this kind"),
        most(
            "long_milling.spindle_W",
            "Power of the hardest cut",
            power.value(),
            "W",
            own(d, "use") * own(d, "spindle_W"),
        )
        .worst(power.at)
        .basis("cutting pressure times metal in a second"),
        most(
            "long_milling.cone_seat",
            "Pull of the hardest cut on the cone of its tool holder over the pull of the spindle",
            seat.value(),
            "x",
            0.5,
        )
        .worst(seat.at)
        .basis("the same as milling.cone_seat"),
    ]
}

/// Price of the long mill with freight and reserve, in US$, and what is in it.
pub fn cost(d: &Design) -> (f64, String) {
    let more = d.rows("LongMill/inputs/more.csv");
    let kg = |n: &str| more.iter().find(|r| &r["item"] == n).unwrap_or_else(|| panic!("no price of {n}")).f("usd");
    let (mut parts, mut metal, mut steps) = (0.0, 0.0, 0.0);
    for r in d.rows("LongMill/data/parts.csv").iter() {
        match &r["make"] {
            "buy" => parts += r.f("usd"),
            _ if r["material"].starts_with("EN AW") => metal += r.f("kg") * kg("aluminium") * 1.4,
            _ if &r["material"] == "mineral" => metal += r.f("kg") * kg("mineral"),
            _ => metal += r.f("kg") * kg("steel") * 1.4,
        }
        steps += (&r["make"] == "buy" && ["M42", "M57"].iter().any(|m| r["material"].starts_with(m))) as u8 as f64;
    }
    let sum = |file: &str| d.rows(file).iter().map(|r| r.f("usd")).sum::<f64>();
    let times = |how: &str| more.iter().find(|r| &r["how"] == how).map_or(1.0, |r| r.f("pieces"));
    let tools = (sum("Mill/inputs/cutters.csv") + sum("LongMill/inputs/cutters.csv")) * times("cutters")
        + sum("LongMill/inputs/heads.csv") * times("heads");
    let extra: f64 = more.iter().filter(|r| &r["how"] == "own").map(|r| r.f("pieces") * r.f("usd")).sum();
    let lines = d.rows("data/cost_lines.csv");
    let drive = lines.iter().find(|l| &l["name"] == "CL57E-4A").expect("price of a drive").f("each_USD");
    let drives = (steps / 4.0_f64).ceil() * drive;
    let wires = super::cost::wires(d, "LongMillCabinet", "");
    let all = (parts + metal + tools + extra + drives + wires) * super::first_line::CELL;
    let text = format!(
        "bought parts US${parts:.0}, metal and sand US${metal:.0}, cutters US${tools:.0}, drives US${drives:.0}, cabinet and wires US${wires:.0}, the rest US${extra:.0}, then 10.5 % freight and spares and 20 % reserve"
    );
    (all, text)
}

/// What the line costs and how long it takes with own mills in place of used ones.
fn saving(d: &Design) -> Vec<Finding> {
    let (each, what) = cost(d);
    let cell = super::milling::cost(d).0 + super::milling::wires(d);
    let lines = d.rows("data/cost_lines.csv");
    let price =
        |n: &str| lines.iter().find(|l| &l["name"] == n).unwrap_or_else(|| panic!("no price of {n}")).f("mid_USD");
    let rows = d.rows("LongMill/data/saving.csv");
    let case = |mills: f64, cell: f64, long: f64| {
        rows.iter()
            .find(|r| {
                r.f("mills") == mills && r.f("cell") == cell && r.f("long") == long && r.f("without_program") == 1.0
            })
            .expect("a case of saving.csv")
    };
    let (used, none) = (case(2.0, 1.0, 0.0), case(0.0, 2.0, 2.0));
    // three used mills with what only they need, and half of moving and connecting the machines of the workshop
    let mills = ["First used mill, 1,050 mm table", "Second used mill, smaller", "Third used mill, smaller"];
    let old = mills.map(price).iter().sum::<f64>()
        + price("Tool holders BT40 with collets")
        + price("Tool setter and edge probe")
        + price("Milling cutters, about 460 h of cutting") // the price of the own mills has a first set in it
        + price("Vices, 6 inch precision") / 3.0 // of six vices the long mills need four
        + 0.5 * (price("Moving and setting up the machines") + price("Connecting them, coolant, air"));
    let new = 2.0 * (cell + each);
    let shop = none.f("ordered_h") * own(d, "shop_usd_h");
    vec![
        most("long_milling.price", "Two mill cells and two long mills over the three used mills that they replace", round(new / old, 2), "x", 1.1)
            .worst(format!("US${new:.0} against US${old:.0}. One long mill US${each:.0}: {what}"))
            .basis("data/parts.csv, inputs/prices.csv and inputs/more.csv. Used mills with holders, cutters, probe, two vices, and half of moving and connecting")
            .note("They cost more (finding F159). What they bring is a workshop without used machines. Outside the limit for the parts of a line (finding F111)"),
        most("long_milling.pay", "Pay for a line without a used mill, over that with the mill cell and two used mills", round(none.f("pay_usd") / used.f("pay_usd"), 3), "x", 1.02)
            .worst(format!("US${} against US${}. Machinist {} h against {} h", &none["pay_usd"], &used["pay_usd"], &none["machinist_h"], &used["machinist_h"]))
            .basis("data/saving.csv, 60 runs of the plan of the line each"),
        most("long_milling.build_days", "Days to build a line without any used mill, 19 times of 20", none.f("days_p95"), "days", 30.0)
            .worst(format!("{} days with the mill cell and two used mills", &used["days_p95"]))
            .basis("data/saving.csv: two mill cells and two long mills. Jobs without a program are counted with assumed times"),
        most("long_milling.ordered", "Hours of milling for a line that neither own mill can do", round(none.f("ordered_h"), 0), "h", 100.0)
            .worst(format!("{} parts, about US${shop:.0} at a milling shop for each line", &none["ordered_parts"]))
            .basis("data/saving.csv. These parts are ordered milled before the start, as bought parts are")
            .note("Whoever keeps one used mill needs no milling shop"),
    ]
}

/// Shape, screws, moves.
pub fn run(d: &Design) -> Vec<Finding> {
    shapes(&Cell::of(d, CELL), d, "longmill", "long mill", false, 4).0
}

/// Safe depths of its cutters.
pub fn depths(d: &Design) -> Vec<Finding> {
    super::chatter::judge(d, &LONG)
}

/// Its axes, angle heads, loads, programs and price.
pub fn work(d: &Design) -> Vec<Finding> {
    let c = &Cell::of(d, CELL);
    let mut out = bridge(c, d);
    out.push(handling(c, d));
    out.extend(heads(d));
    out.push(accuracy(d));
    out.extend(cuts(d));
    out.extend(loads(c, d));
    out.extend(rest(c, d));
    out.push(supply(d, PLAN));
    out.extend(programs(d, PLAN));
    out.push(hold(d, PLAN));
    out.extend(super::longbed::run(d));
    out.extend(saving(d));
    out
}

/// Every fault on a line of its own.
pub fn every(d: &Design) -> bool {
    let all = shapes(&Cell::of(d, CELL), d, "longmill", "long mill", false, usize::MAX).0;
    for f in &all {
        println!("{}", f.line());
        if f.status == Status::Fail {
            f.worst.split(", ").for_each(|w| println!("    {w}"));
        }
    }
    all.iter().all(|f| f.status == Status::Pass)
}
