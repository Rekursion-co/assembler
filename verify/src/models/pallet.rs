//! The pallets of the mill cell: does every blank find a place for its clamps, do bars and clamps hold, does a cutter meet them,
//! and can a person handle a full pallet? Sizes are in design/Mill/inputs/pallet.csv, the drawing in design/Mill/pallet/data.
//!
//! Places: u along the pallet and v across it from its left front corner, heights from its top, all in mm.

use std::collections::{BTreeSet, HashMap};
use std::f64::consts::PI;

use super::beams::{ALUMINIUM, Grid, P3, STEEL, Section};
use super::chatter::{RESERVE, mills};
use super::milling::{process, tooth_force};
use super::motorcell::{Cell, loose, screws, standing};
use crate::judge::{Finding, Worst, least, most, none, round};
use crate::table::{Design, Row, num, numbers};

const G: f64 = 9.81;
/// Strengths in N/mm². Plate EN AW-6082 T651: yield 240, breaks at 295. Bars of C45, hardened and tempered: 490 and 700.
const PLATE: (f64, f64) = (240.0, 295.0);
const BAR: (f64, f64) = (490.0, 700.0);
/// A screw of class 12.9 begins to yield at this.
const SCREW: f64 = 1100.0;

pub fn size(d: &Design, name: &str) -> f64 {
    let rows = d.rows("Mill/inputs/pallet.csv");
    rows.iter().find(|r| &r["name"] == name).unwrap_or_else(|| panic!("no size {name}")).f("value")
}

/// A blank where it stands: a along u, b along v, how high it is and how low a tool comes beside the bars.
pub struct Blank {
    pub name: String,
    pub work: Row,
    pub u: f64,
    pub v: f64,
    pub a: f64,
    pub b: f64,
    pub high: f64,
    pub low: f64,
    pub clamps: Vec<f64>,
}

pub struct Bar {
    row: f64,   // where the blanks of its clamps begin
    front: f64, // its stop face
    screws: Vec<f64>,
}

pub struct Loaded {
    pub name: String,
    pub blanks: Vec<Blank>,
    pub bars: Vec<Bar>,
    empty_above: bool, // the place above it in the store stays empty
}

/// Every pallet of the plan of the mill cell with its blanks, bars and clamps.
pub fn loaded(d: &Design) -> Vec<Loaded> {
    loaded_of(d, "Mill", "flanks")
}

/// The same for the pallets of another mill. `flanks`: its table of how low the tools come beside each blank.
pub fn loaded_of(d: &Design, folder: &str, flanks: &str) -> Vec<Loaded> {
    let t = |name: &str| d.rows(&format!("{folder}/data/{name}.csv"));
    let (work, flanks) = (t("work"), t(flanks));
    let by = |t: &[Row]| -> HashMap<String, Row> { t.iter().map(|r| (r["program"].to_string(), r.clone())).collect() };
    let (work, flanks) = (by(&work), by(&flanks));
    let mut bars: HashMap<String, Vec<Row>> = HashMap::new();
    for r in t("clamps").iter() {
        bars.entry(r["pallet"].to_string()).or_default().push(r.clone());
    }
    (t("pallets").iter())
        .map(|r| {
            let mut blanks: Vec<Blank> = (r["programs"].split('|'))
                .map(|q| {
                    let (name, at) = q.split_once('@').expect("a place");
                    let at = numbers(at, &[',']);
                    let w = work.get(name).unwrap_or_else(|| panic!("{name} is not in work.csv")).clone();
                    let f = flanks.get(name).unwrap_or_else(|| panic!("{name} is not in flanks.csv"));
                    let turned = at.len() > 2;
                    let (long, short) = (w.f("x").max(w.f("y")), w.f("x").min(w.f("y")));
                    let (a, b) = if turned { (short, long) } else { (long, short) };
                    let low = &f[if turned { "short" } else { "long" }];
                    // no program at hand: outline programs never come lower than 8 mm
                    let low = if low.is_empty() { 8.0 } else { num(low) };
                    // the long mill takes no blank that is thicker than its program knows, and its table has no such column
                    let high = w.f("z") + f.get("thicker").map_or(0.0, num);
                    Blank { name: name.into(), work: w, u: at[0], v: at[1], a, b, high, low, clamps: vec![] }
                })
                .collect();
            let rows = bars.remove(&r["pallet"] as &str).unwrap_or_default();
            for q in rows.iter().flat_map(|q| q["clamps"].split_whitespace()) {
                let (i, u) = q.split_once(':').expect("blank:place");
                if let Some(b) = blanks.get_mut(num(i) as usize - 1) {
                    b.clamps.push(num(u));
                }
            }
            let bars = (rows.iter())
                .map(|q| Bar { row: q.f("row"), front: q.f("bar"), screws: numbers(&q["screws"], &[' ']) })
                .collect();
            Loaded { name: format!("pallet {}", &r["pallet"]), blanks, bars, empty_above: &r["empty_above"] == "1" }
        })
        .collect()
}

/// Is every clamp of every pallet where a bar can stand and a jaw can press on its blank, and on nothing else?
fn places(d: &Design, all: &[Loaded]) -> Finding {
    let (bad, count) = misplaced(d, all);
    none("milling.clamp_places", "Bars and clamps of all pallets that find no place", "faults", &bad, 4).basis(format!(
        "{count} clamps and {} bars of data/clamps.csv on {} pallets: groove, threads, way of the jaw, blank and neighbours",
        all.iter().map(|l| l.bars.len()).sum::<usize>(),
        all.len()
    ))
}

/// Everything that is wrong with the places of bars and clamps, and the number of clamps.
pub fn misplaced(d: &Design, all: &[Loaded]) -> (Vec<String>, usize) {
    let s = |n: &str| size(d, n);
    let (first, each) = (s("clamp_first"), s("clamp_each"));
    let half = s("jaw_wide") / 2.0;
    let whole = |v: f64| (v - v.round()).abs() < 1e-6;
    let mut bad = vec![];
    let mut count = 0;
    for l in all {
        let mut say = |text: String| bad.push(format!("{}: {text}", l.name));
        let mut stop = s("stop_deep");
        for b in &l.bars {
            if (b.row - stop).abs() > 1e-6 {
                say(format!("the row at {} stands before no bar", b.row));
            }
            stop = b.front;
            let step = (b.front - s("bar_deep") / 2.0 - s("hole_first_v")) / s("raster");
            if !whole(step) || step < 0.0 || b.front > s("wide") {
                say(format!("no groove for a bar at {}", b.front));
                continue;
            }
            // the columns whose threads lie under this place
            let fits = |u: &f64| {
                let c = (u - s("hole_first_u")) / s("hole_each");
                whole(c) && c >= 0.0 && c < s("holes") && c.round() as i64 % 4 == step.round() as i64 % 4
            };
            if s("families") != 4.0 || b.screws.len() < 5 || !b.screws.iter().all(fits) {
                say(format!("no threads for the bar at {}", b.front));
            }
        }
        for (i, q) in l.blanks.iter().enumerate() {
            let Some(bar) = l.bars.iter().find(|b| (b.row - q.v).abs() < 1e-6) else {
                say(format!("{} leans on no bar", q.name));
                continue;
            };
            let out = bar.front - s("bar_deep") - q.v - q.b;
            if out < s("play") - 1e-6 || out > s("stroke") {
                say(format!("a jaw must stand out {out:.1} mm to {}", q.name));
            }
            // the store has 105 mm from pallet to pallet. Over the front strip the arm passes when it fetches the pallet above
            let top = s("board") + q.high;
            if !l.empty_above && (top > 100.0 || q.v < 32.0 && top > 72.0) {
                say(format!("{} is too high for the store", q.name));
            }
            if q.clamps.is_empty() {
                say(format!("no clamp for {}", q.name));
            }
            for c in &q.clamps {
                count += 1;
                let n = (c - first) / each;
                let on = if q.a >= 2.0 * half + 2.0 {
                    c - half >= q.u + 0.9 && c + half <= q.u + q.a - 0.9
                } else {
                    (c - q.u - q.a / 2.0).abs() < 1.6
                };
                let other = l
                    .blanks
                    .iter()
                    .enumerate()
                    .any(|(j, o)| j != i && o.v == q.v && c + half + 0.5 > o.u && c - half - 0.5 < o.u + o.a);
                if !whole(n) || n < 0.0 || n >= s("clamps") || !on || other {
                    say(format!("the clamp at {c} misses {}", q.name));
                }
            }
        }
        for b in &l.bars {
            let own: Vec<f64> =
                l.blanks.iter().filter(|q| q.v == b.row).flat_map(|q| q.clamps.iter().copied()).collect();
            let unlike: BTreeSet<i64> = own.iter().map(|c| c.round() as i64).collect();
            if unlike.len() < own.len() || own.len() as f64 > s("row_clamps") {
                say(format!("{} clamps in the bar at {}", own.len(), b.front));
            }
        }
    }
    (bad, count)
}

/// Do the clamps hold every blank on its pallet, or does it tip or slide under the hardest cut?
fn hold(d: &Design, all: &[Loaded]) -> Finding {
    let p = |n: &str| process(d, n);
    let (table, metals, cutters) = (d.rows("Mill/data/depths.csv"), d.rows("Mill/inputs/metals.csv"), mills(d));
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
    let mut low = Worst::least();
    for q in all.iter().flat_map(|l| &l.blanks) {
        let press = p("clamp_N") * q.clamps.len() as f64;
        for c in q.work["cutters"].split_whitespace().filter_map(|c| c.split(':').next()) {
            let Some(t) = cutters.iter().find(|t| t.id == c) else { continue };
            // the longer cutters begin where the next shorter one ends
            let shorter = cutters.iter().filter(|o| o.dia == t.dia && o.reach < t.reach - 1.0);
            let above = shorter.map(|o| o.reach).fold(0.0, f64::max);
            let f = force[&(t.id.clone(), q.work["metal"].to_string())];
            let lever = (q.high - above).max(4.0);
            // friction on both sides, and the height of the clamp, hold the blank down
            let tip = press * (p("clamp_mu") * q.b + p("clamp_mm").min(q.high) / 2.0) / (f * lever);
            let slide = press * 2.0 * p("clamp_mu") / f;
            low.see(
                tip.min(slide),
                format!("{} with {c}, {:.0} mm between bar and clamps, {:.0} mm high, {f:.0} N", q.name, q.b, q.high),
            );
        }
    }
    least(
        "milling.hold",
        "Hold of the clamps on a pallet over the hardest cut at the top of a blank",
        low.value(),
        "x",
        1.99,
    )
    .worst(low.at)
    .basis(format!("{:.0} N for each clamp of data/clamps.csv, friction 0.2, a face 5 mm high", p("clamp_N")))
    .note("Calculated only. F04 says what happens if a blank comes loose. Trial P16 pulls on clamped blanks")
}

/// How much stronger than the load is each part between the screw of a clamp and the pallet?
fn strength(d: &Design, all: &[Loaded]) -> Finding {
    let s = |n: &str| size(d, n);
    let force = process(d, "clamp_N");
    let mut low = Worst::least();
    // Land between two grooves. Two ribs carry, the third is cut by the pockets of the jaws. The middle one has a hole for
    // each screw of the bar. The force of one clamp spreads over the way to the next one. Friction does not count
    let land = s("raster") - s("groove_wide");
    let touch = s("rib_high") - 0.2; // edges are broken
    let line = force / (2.0 * s("clamp_each") - 5.4); // N for each mm of a rib
    let bend = line * (s("groove_deep") - touch / 2.0) / (land * land / 6.0);
    let shear = line / land;
    let mut all_of = vec![];
    let mut see = |low: &mut Worst, v: f64, at: String| {
        all_of.push(format!("{at} {v:.1}"));
        low.see(v, at);
    };
    see(&mut low, PLATE.0 / (bend * bend + 3.0 * shear * shear).sqrt(), "land between two grooves".into());
    see(&mut low, PLATE.0 / (line / touch), "sides of the grooves".into());
    // threads after VDI 2230: the inner thread is sheared off round the outer edge of the screw, through 0.875 of the wall
    let thread = |dia: f64, long: f64, shear: f64| PI * dia * long * 0.875 * shear;
    let bar = s("bar_N");
    let long = s("thread_mm").min(20.0 - (s("bar_high") - 5.3));
    see(&mut low, thread(5.0, long, 0.6 * PLATE.1) / bar, "thread M5 in the pallet".into());
    see(&mut low, SCREW / (1.25 * bar / 14.2), "screw M5 of a bar".into());
    // the screw of a clamp with its jaw all the way out
    let left = s("screw_long") + s("jaw_deep") - s("dog_mm") - s("stroke") - s("pocket_deep");
    see(&mut low, thread(6.0, left, 0.6 * BAR.1) / force, format!("thread M6 of a clamp, {left:.1} mm of it left"));
    see(&mut low, s("key_Nm") / (0.2 * force * 0.006), "key of 3 mm".into());
    let floor = s("jaw_deep") - s("dog_mm");
    see(&mut low, 0.58 * BAR.0 / (force / (PI * 4.0 * floor)), "jaw under the pin of the screw".into());
    for q in all.iter().flat_map(|l| &l.blanks) {
        let (yields, spring) = if &q.work["metal"] == "steel" { (235.0, 210e3) } else { (PLATE.0, 69e3) };
        let high = (s("board") + q.high).min(s("jaw_top")) - s("board") - 0.2;
        low.see(yields / (force / (q.a.min(s("jaw_wide")) * high)), format!("side of {}", q.name));
        let bears = PI * PI * spring * q.a * q.high.powi(3) / (12.0 * 0.91 * q.b * q.b);
        low.see(bears / (force * q.clamps.len() as f64), format!("{} as a thin sheet pressed from the side", q.name));
    }
    least("milling.clamp_strength", "Strength of grooves, threads, screws, jaws and blanks over the force of the clamps", low.value(), "x", 1.2)
        .worst(low.at)
        .basis(format!("{force:.0} N for a clamp, all of it through the grooves, {bar:.0} N for a screw M5. Plate EN AW-6082 T651, bars and jaws of C45, tempered. {}", all_of.join(", ")))
        .note("By hand, without a torque key, a person can pull harder. Trial P31 measures it")
}

/// A row presses its bar away while the next row is still empty. Do the screws of the bar keep it down?
fn tips(d: &Design, all: &[Loaded]) -> Finding {
    let s = |n: &str| size(d, n);
    let push = process(d, "clamp_N") * s("screw_axis");
    let mut low = Worst::least();
    for l in all {
        let count = |v: f64| l.blanks.iter().filter(|q| q.v == v).map(|q| q.clamps.len()).sum::<usize>() as f64;
        low.see(
            s("stop_screws") * s("bar_N") * s("stop_deep") / 2.0 / (count(s("stop_deep")) * push),
            format!("{}, front stop", l.name),
        );
        for b in &l.bars {
            // the row in front pushes with its clamps, the row behind through its blanks. Never both at once in the worst case
            let n = count(b.row).max(count(b.front));
            let keeps = b.screws.len() as f64 * s("bar_N") * s("bar_deep") / 2.0;
            low.see(keeps / (n * push), format!("{}, bar at {}, {n:.0} clamps", l.name, b.front));
        }
    }
    least("milling.bar_tips", "Screws of a bar over the moment with which one row alone tips it", low.value(), "x", 1.4)
        .worst(low.at)
        .basis(format!("the clamps push {} mm over the pallet, {:.0} N for a screw", s("screw_axis"), s("bar_N")))
}

/// The jaws must bridge the way from groove to groove, and blanks of unlike depth in one row.
fn stroke(d: &Design) -> Finding {
    let s = |n: &str| size(d, n);
    let needs = s("raster") + s("row_mm") + s("play");
    least("milling.clamp_stroke", "Stroke of a jaw over what it must bridge", round(s("stroke") / needs, 3), "x", 1.0)
        .worst(format!(
            "{needs:.1} mm: {} from groove to groove, {} between the blanks of a row, {} to spare",
            s("raster"),
            s("row_mm"),
            s("play")
        ))
        .basis("inputs/pallet.csv")
}

/// Does any tool come down to the bars beside a blank?
fn clear(d: &Design, all: &[Loaded]) -> Finding {
    let s = |n: &str| size(d, n);
    let mut low = Worst::least();
    let flanks = d.rows("Mill/data/flanks.csv");
    let unread: BTreeSet<&str> = flanks.iter().filter(|r| r["long"].is_empty()).map(|r| &r["program"]).collect();
    let mut guessed = 0;
    for q in all.iter().flat_map(|l| &l.blanks) {
        low.see(s("board") + q.low - s("bar_high"), q.name.clone());
        guessed += unread.contains(q.name.as_str()) as usize;
    }
    least("milling.clamp_clear", "Height of the lowest tool beside a blank over the bars", low.value(), "mm", s("clear") - 1e-6)
        .worst(low.at)
        .basis("data/flanks.csv, read from the milling programs by design/Mill/src/flanks.py. Every screw ends below the top of its bar")
        .note(format!("{guessed} blanks count with the 8 mm of the outline programs, because their program was not at hand"))
}

/// What a full pallet weighs, and what a person has to lift.
fn weight(d: &Design, all: &[Loaded]) -> Vec<Finding> {
    let own = d.json("Mill/pallet/data/weights.json");
    let own = |n: &str| own[n].as_f64().expect("a weight");
    let (mut full, mut blank) = (Worst::most(), Worst::most());
    let mut kilos = vec![];
    for l in all {
        let mut kg = own("pallet") + own("bar") * l.bars.len() as f64;
        for q in &l.blanks {
            let one = q.a * q.b * q.high * if &q.work["metal"] == "steel" { 7.85e-6 } else { 2.7e-6 };
            blank.see(one, q.name.clone());
            kg += one;
        }
        full.see(kg, l.name.clone());
        kilos.push(kg);
    }
    kilos.sort_by(f64::total_cmp);
    let more = d.rows("Mill/inputs/more.csv");
    let table = more.iter().any(|r| &r["item"] == "lifting table at the hatch" && r.f("pieces") >= 1.0);
    let lifts = if table { blank } else { full.clone() };
    let kg = full.value().unwrap_or(f64::NAN);
    vec![
        most("milling.pallet_kg", "Weight of the heaviest full pallet", round(kg, 1), "kg", size(d, "full_kg") + 0.05)
            .worst(full.at)
            .basis(format!(
                "pallet {:.1} kg, {:.1} kg for each bar, blanks as solid blocks. Half of the pallets weigh over {:.1} kg",
                own("pallet"),
                own("bar"),
                kilos[kilos.len() / 2]
            ))
            .note("Arm, store and Y drive are counted for 20 kg in milling.axes"),
        most("milling.lifting", "Heaviest thing that a person lifts at the hatch of the mill cell", lifts.value().map(|v| round(v, 1)), "kg", 13.0)
            .worst(lifts.at)
            .basis(format!("limit: a woman, close to the body, at the height of the elbow, HSE leaflet INDG143. A lifting table takes the pallet, which only slides: {:.0} N at friction 0.2", 0.2 * kg * G))
            .note("The hatch is low, about 0.3 m over the floor. There the same leaflet allows only 7 kg at arm's length"),
    ]
}

/// Stiffness of the middle of a pallet with only its front stop and one bar at the back, over a plain plate. The model of
/// chatter counts with a plain plate. The bars are beams of their own, tied to the plate at each of their screws only.
fn bends(d: &Design) -> Finding {
    let s = |n: &str| size(d, n);
    let h = s("high");
    // layers from below: whole, with holes, with holes and grooves. (thickness, share that carries)
    let holes = s("thread_mm") + 2.5;
    let left = s("holes_left");
    let open = s("groove_wide") / s("raster");
    let layers = [(h - holes, 1.0), (holes - s("groove_deep"), left), (s("groove_deep"), left * (1.0 - open))];
    let (mut z, mut a, mut m) = (0.0, 0.0, 0.0);
    for (t, e) in layers {
        a += t * e;
        m += t * e * (z + t / 2.0);
        z += t;
    }
    let mid = m / a;
    let (mut z, mut i) = (0.0, 0.0);
    for (t, e) in layers {
        i += e * (t.powi(3) / 12.0 + t * (z + t / 2.0 - mid).powi(2));
        z += t;
    }
    let (soft, thin) = (i / (h.powi(3) / 12.0), a / h);
    let scaled = |q: Section, area: f64, bend: f64| Section {
        ea: q.ea * area,
        gay: q.gay * area,
        gaz: q.gaz * area,
        gj: q.gj * bend,
        eiy: q.eiy * bend,
        eiz: q.eiz * area,
        kg: q.kg,
    };
    let xs: Vec<f64> =
        [-243.0, -218.0].into_iter().chain((0..11).map(|i| -210.0 + 40.0 * i as f64)).chain([218.0, 243.0]).collect();
    let far = s("wide") - 2.0 - s("bar_deep") / 2.0 - 120.0; // the last place of a bar
    let ys = [s("stop_deep") / 2.0 - 120.0, -80.0, -40.0, 0.0, 40.0, 80.0, far];
    let give = |real: bool| -> f64 {
        let m = |x: f64, y: f64, z: f64| -> P3 { [x / 1000.0, y / 1000.0, z / 1000.0] };
        let mut at: Vec<P3> = xs.iter().flat_map(|x| ys.iter().map(move |y| m(*x, *y, 0.0))).collect();
        let n = |i: usize, j: usize| i * ys.len() + j;
        let own = at.len();
        let top = if real { h - mid } else { h / 2.0 };
        if real {
            for y in [ys[0], far] {
                at.extend(xs[2..13].iter().map(|x| m(*x, y, top + s("bar_high") / 2.0)));
            }
        }
        let mut g = Grid::new(at);
        let part = |v: &[f64], i: usize, end: f64| {
            let low = if i == 0 { -end } else { (v[i - 1] + v[i]) / 2.0 };
            let high = if i + 1 == v.len() { end } else { (v[i] + v[i + 1]) / 2.0 };
            (high - low) / 1000.0
        };
        let plate = |wide: f64| {
            let q = Section::bar(ALUMINIUM, wide, h / 1000.0);
            let q = if real { scaled(q, thin, soft) } else { q };
            Section { gj: q.gj / 2.0, ..q } // twisted along both sides at once
        };
        for i in 0..xs.len() {
            for j in 0..ys.len() {
                if i + 1 < xs.len() {
                    g.beam(n(i, j), n(i + 1, j), &plate(part(&ys, j, 120.0)), [0.0, 0.0, 1.0]);
                }
                if j + 1 < ys.len() {
                    g.beam(n(i, j), n(i, j + 1), &plate(part(&xs, i, 250.0)), [0.0, 0.0, 1.0]);
                }
            }
        }
        // lips at both ends, cams beside them, springs as in the model of chatter
        for (i, k) in [(0, 150e6), (1, 120e6), (xs.len() - 2, 120e6), (xs.len() - 1, 150e6)] {
            for j in 0..ys.len() {
                let share = part(&ys, j, 120.0) / 0.24;
                g.spring(None, n(i, j), g.at[n(i, j)], [40e6 * share, 27e6 * share, k * share, 0.0, 0.0, 0.0]);
            }
        }
        if real {
            let wall = s("bar_deep") - s("pocket_deep");
            let (k, high) = (s("joint") * 1e6, s("bar_high") / 1000.0);
            // the hole for each clamp takes half of the height over a third of the way
            let stop = scaled(Section::bar(STEEL, s("stop_deep") / 1000.0, high), 0.9, 0.9);
            let bar = scaled(Section::bar(STEEL, wall / 1000.0, high), 0.8, 0.8);
            for (b, (j, sec, every)) in [(0, stop, 1), (ys.len() - 1, bar, 2)].into_iter().enumerate() {
                for i in 0..11 {
                    let me = own + 11 * b + i;
                    if i + 1 < 11 {
                        g.beam(me, me + 1, &sec, [0.0, 0.0, 1.0]);
                    }
                    let mut p = g.at[n(i + 2, j)];
                    p[2] = top / 1000.0;
                    // pressed together at each screw. Between two screws they only stay at the same height and lie flat
                    let slide = if i % every == 0 { k } else { 0.0 };
                    g.spring(Some(n(i + 2, j)), me, p, [slide, slide, 5e8, 1e5, 0.0, 0.0]);
                }
            }
        }
        let load = n(7, 3); // u 240, v 120: the middle
        let mut f = vec![0.0; g.size()];
        g.load(load, g.at[load], 2, 1.0, &mut f);
        g.solve(&f)[6 * load + 2]
    };
    least(
        "milling.pallet_bends",
        "Stiffness of a pallet with one row over the plain plate that the model of chatter uses",
        round(give(false) / give(true), 3),
        "x",
        0.97,
    )
    .worst(format!(
        "grooves and threads alone leave {soft:.2} of the stiffness of the plate, front stop and bar give some back"
    ))
    .basis(format!(
        "plate of 25 mm on a grid of beams, steel bars tied to it at their screws with {} N/µm each",
        s("joint")
    ))
    .note("Below 0.97 the safe depths of data/depths.csv have no reserve for a bad day (tried in chatter.bad_day)")
}

/// Three pallets stand in the cell and three outside. Are there enough bars for any six that follow each other?
fn stock(d: &Design, all: &[Loaded]) -> Finding {
    let more = d.rows("Mill/inputs/more.csv");
    let have = |n: &str| more.iter().find(|r| &r["item"] == n).map_or(0.0, |r| r.f("pieces"));
    let six = have("pallets") as usize;
    let mut worst = Worst::most();
    for w in all.windows(six.max(1)) {
        let bars = w.iter().map(|l| l.bars.len()).sum::<usize>() as f64;
        worst.see(bars, format!("{} and the next {}", w[0].name, six.max(1) - 1));
    }
    most(
        "milling.clamp_stock",
        "Bars that pallets need at the same time over those that belong to the cell",
        worst.value().map(|v| round(v / have("bars with clamps"), 3)),
        "x",
        1.0,
    )
    .worst(worst.at.clone())
    .basis(format!(
        "{six} pallets in the order of data/pallets.csv, {:.0} bars of inputs/more.csv, each with all its clamps",
        have("bars with clamps")
    ))
}

/// Does the drawing of pallet, stop, bars and clamps fit together?
fn drawn(d: &Design) -> Finding {
    let c = Cell::of(d, "Mill/pallet");
    let mut bad = standing(&c, d);
    let (screw, count) = screws(&c, d);
    bad.extend(screw);
    bad.extend(loose(&c, d));
    none(
        "milling.pallet_drawn",
        "Parts of the drawn pallet that overlap, hang loose or miss their screws",
        "faults",
        &bad,
        4,
    )
    .basis(format!("{} parts and {count} screws of design/Mill/pallet/data", c.parts.len()))
}

pub fn run(d: &Design) -> Vec<Finding> {
    let all = loaded(d);
    let mut out = vec![places(d, &all), hold(d, &all), strength(d, &all), tips(d, &all), stroke(d), clear(d, &all)];
    out.extend(weight(d, &all));
    out.extend([bends(d), stock(d, &all), drawn(d)]);
    out
}
