//! Making: can the parts be held, drilled, threaded and finished as the programs and drawings say?

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};

use serde_json::Value;

use crate::judge::{Finding, Worst, missing, most, none, round};
use crate::table::{Design, Row, array, axis, floats, found, num, numbers, re, text};

type Pair = (String, String);
type Box3 = ([f64; 3], [f64; 3]);

// ISO 2306 drill sizes for coarse threads
const CORE: [(f64, f64); 9] =
    [(2.0, 1.6), (2.5, 2.05), (3.0, 2.5), (4.0, 3.3), (5.0, 4.2), (6.0, 5.0), (8.0, 6.8), (10.0, 8.5), (12.0, 10.2)];

fn six(v: &Value) -> Box3 {
    let v = floats(v);
    ([v[0], v[1], v[2]], [v[3], v[4], v[5]])
}

fn three(v: &[f64]) -> [f64; 3] {
    [v[0], v[1], v[2]]
}

/// The two directions beside k.
fn beside(k: usize) -> [usize; 2] {
    [[1, 2], [0, 2], [0, 1]][k]
}

fn through(b: &Box3, p: &[f64; 3], k: usize) -> bool {
    beside(k).iter().all(|&i| b.0[i] < p[i] && p[i] < b.1[i])
}

/// The bodies of every bracket, from Stages/shapes.json.
fn shapes(d: &Design) -> HashMap<String, Vec<Box3>> {
    let all = d.json("Stages/shapes.json");
    all.as_object().unwrap().iter().map(|(no, s)| (no.clone(), array(&s["add"]).iter().map(six).collect())).collect()
}

/// Texts in their first order, each once, short enough for a table.
fn once(bad: &[String]) -> String {
    let mut seen = HashSet::new();
    let text = bad.iter().filter(|b| seen.insert(*b)).cloned().collect::<Vec<_>>().join("; ");
    text.chars().take(90).collect()
}

fn grip(d: &Design) -> Finding {
    let c = d.rows("Outlines/clamping.csv");
    let (mut n, mut worst) = (0, Worst::most());
    for r in c.iter().filter(|r| r.f("grip_mm") < (r.f("cut_deep_mm") / 5.0).max(8.0) - 0.11) {
        n += 1;
        worst.see(r.f("cut_deep_mm"), &r["program"]);
    }
    most("making.grip", "Milling set-ups that hold the block on less than 8 mm", n as f64, "set-ups", 0.0)
        .worst(worst.at)
        .basis("shop rule: hold at least 8 mm and a fifth of the depth cut")
        .note(format!("{} set-ups. Do not run these programs.", c.len()))
}

fn bores(d: &Design) -> Finding {
    let bad: Vec<String> = (d.rows("Outlines/index.csv").iter())
        .filter(|r| r["note"].contains("boring head"))
        .map(|r| r["key"].into())
        .collect();
    none("making.bores", "Milled parts with a fit that no program finishes to size", "parts", &bad, 3)
        .basis("H6 and H7 need a reamer or boring head")
}

/// The cover of a screw end has to press on the two bearings and not on the block, so their pocket is a little less deep than both.
fn pairs(d: &Design) -> Finding {
    let size = re(r"pocket ([\d.]+) H6 x ([\d.]+) mm.*0\.05 mm less deep");
    let milled: BTreeMap<String, String> =
        d.rows("Outlines/index.csv").iter().map(|r| (r["key"].into(), r["note"].into())).collect();
    let (mut n, mut bad) = (0, vec![]);
    for r in d.rows("Stages/stageparts.csv").iter() {
        let Some(m) = size.captures(&r["note"]) else { continue };
        n += 1;
        let deep = format!("0.05 less deep than both, {} in the program", round(num(&m[2]) - 0.05, 2));
        if !milled.get(&r["name"]).is_some_and(|q| q.contains(&deep)) {
            bad.push(r["name"].to_string());
        }
    }
    if n == 0 {
        bad.push("no pocket found".into());
    }
    none("making.pairs", "Pockets for two bearings that are milled as deep as both", "parts", &bad, 3)
        .basis(format!("{n} pockets: notes of Stages/stageparts.csv against Outlines/index.csv"))
}

fn tapping(d: &Design) -> Vec<Finding> {
    let mut files: Vec<String> = d.of_machines(r"^holes\.csv$").into_iter().map(|f| f.1).collect();
    files.push("Frame/holes.csv".into());
    let (mut wrong, mut n) = (0, 0);
    for f in files {
        for h in d.rows(&f).iter().filter(|h| &h["kind"] == "tapped") {
            if let Some(core) = CORE.iter().find(|c| c.0 == h.f("M")) {
                n += 1;
                wrong += ((h.f("dia") - core.1).abs() > 0.11) as i32;
            }
        }
    }
    let odd: Vec<String> = (d.rows("Outlines/tools.csv").iter())
        .filter(|t| &t["kind"] == "drill")
        .filter(|t| [2.0, 3.0, 4.0, 6.0, 8.0].iter().any(|m| (t.f("dia_mm") - 0.84 * m).abs() < 0.001))
        .map(|t| t["dia_mm"].into())
        .collect();
    vec![
        most(
            "making.thread_drills",
            "Tapped holes of the machines and frame drilled to an unsuitable size",
            (n > 0).then_some(wrong as f64),
            "holes",
            0.0,
        )
        .basis("ISO 2306")
        .note(format!("{n} tapped holes")),
        none(
            "making.thread_size_drills",
            "Drills in the milling programs that are 0.84 times a thread size and are followed by no tap",
            "drills",
            &odd,
            99,
        )
        .basis("ISO 2306")
        .note("The brackets and drive parts model a thread as 0.84·M. Buyable drills are 2.5, 3.3 and 1.6 mm."),
    ]
}

fn drawings(d: &Design) -> Finding {
    let bad: Vec<String> = (d.rows("data/drawcheck.csv").iter())
        .filter(|r| &r["result"] != "agrees")
        .map(|r| format!("{} {}", &r["machine"], &r["sheet"]))
        .collect();
    none("making.drawings_agree", "Drawing sheets that do not agree with the parts list", "sheets", &bad, 4)
        .basis("data/drawcheck.csv")
}

/// Every made part outside the machine folders needs a sheet that was read back against its solid.
fn drawn(d: &Design) -> Finding {
    let mut need: BTreeSet<String> = BTreeSet::new();
    need.extend(d.rows("Stages/stageparts.csv").iter().map(|r| r["name"].to_string()));
    let brackets = d.rows("Stages/adapters.csv");
    need.extend(brackets.iter().filter(|r| !r["no"].is_empty() && !r["size"].is_empty()).map(|r| r["no"].to_string()));
    let units: Vec<Row> = (["Units/units", "Units/feeds", "Slides/slides", "Slides/own"].iter())
        .flat_map(|t| d.rows(&format!("{t}.csv")).to_vec())
        .collect();
    need.extend(units.iter().map(|r| r["name"].to_string()));
    let no_sheet = |r: &Row| r["material"].contains("printed") || r["material"].contains("nothing to make");
    for r in d.rows("Holders/holders.csv").iter().filter(|r| !no_sheet(r)) {
        // the flange plate of the lift brake is a unit
        let same = |u: &&Row| u["machine"] == r["machine"] && u["item"] == r["item"];
        let plate: Vec<String> = units.iter().filter(same).map(|u| u["name"].into()).collect();
        if r["solid"].starts_with("no file") && !plate.is_empty() {
            need.extend(plate);
        } else {
            need.insert(r["no"].into());
        }
    }
    let read = d.rows_if("data/sheetcheck.csv");
    let mut good: HashSet<String> = HashSet::new();
    for r in read.iter().flat_map(|t| t.iter()).filter(|r| &r["result"] == "agrees" && d.exists(&r["file"])) {
        // brackets and holders go by their number
        if let Some(no) = found(r"^([HJ]\d+)_", &r["part"]) {
            good.insert(no);
        }
        good.insert(r["part"].into());
    }
    let gone: Vec<String> = need.iter().filter(|n| !good.contains(*n)).cloned().collect();
    let q = "Brackets, drive parts, holders, slides, units and feeds without a sheet that agrees with the solid";
    none("making.undrawn_parts", q, "parts", &gone, 3)
        .basis("data/sheetcheck.csv, read back from the PDF by src/sheetcheck.py")
        .note(format!("{} parts. A STEP file carries no fits, threads or finish.", need.len()))
}

/// Turned parts whose sheet has no steps for the lathe.
fn lathe_steps(d: &Design) -> Finding {
    let sheets = d.rows_if("data/sheets.csv").filter(|t| !t.is_empty());
    let is_turned =
        |r: &&Row| re("turned|ground rod|h6 pin").is_match(&r["material"]) && !r["material"].contains("printed");
    let turned: Vec<&Row> = sheets.iter().flat_map(|t| t.iter()).filter(is_turned).collect();
    let gone: Vec<String> = turned.iter().filter(|r| r.f("lathe_steps") == 0.0).map(|r| r["part"].into()).collect();
    let n = sheets.is_some().then_some(gone.len() as f64);
    most("making.lathe_steps", "Turned parts without steps for the lathe", n, "parts", 0.0)
        .worst(gone.iter().take(3).cloned().collect::<Vec<_>>().join(", "))
        .basis("data/sheets.csv")
        .note(format!("{} parts are named as turned", turned.len()))
}

/// Every fit needs a line in the plan: limits, a tool that uses up a third of them at most, how many, and what happens with a wrong part.
fn inspection(d: &Design) -> Finding {
    let some = |p: &str| d.rows_if(p).filter(|t| !t.is_empty());
    let (fits, plan) = (some("data/fits.csv"), some("Parts/inspection.csv"));
    let q = "Fits without a line in the inspection plan, or with a tool that is too coarse for them";
    let basis = "a tool may be off by a third of the limits at most, usual shop rule";
    let (Some(fits), Some(plan)) = (fits, plan) else {
        return missing("making.inspection", q, basis, "No list of fits, or no plan.");
    };
    let gauges = d.rows("Parts/gauges.csv");
    let tool = |t: &str| t.split(',').next().unwrap().to_string();
    let off: HashMap<String, f64> = gauges.iter().map(|r| (tool(&r["tool"]), r.f("can_be_off_mm"))).collect();
    let mut on: HashMap<Pair, Vec<&Row>> = HashMap::new();
    let mut bad = vec![];
    for r in plan.iter() {
        let line = r["sheet"].rsplit("line ").next().unwrap();
        on.entry((r["part"].into(), line.into())).or_default().push(r);
        let wide = r.f("upper_mm") - r.f("lower_mm");
        let coarse = off.get(&tool(&r["tool"])).unwrap_or(&9.0) > &(wide / 3.0 + 1e-9);
        if coarse || r["if_wrong"].is_empty() || r["how_many"].is_empty() {
            bad.push(format!("{} {}", &r["part"], &r["what"]));
        }
    }
    for r in fits.iter() {
        let near = |p: &Row, k: &str| (p.f(k) - r.f(k)).abs() < 1e-6;
        let same = |p: &&Row| p.f("size") == r.f("size") && near(p, "upper_mm") && near(p, "lower_mm");
        let there = on.get(&(r["part"].into(), r["line"].into()));
        if !there.is_some_and(|t| t.iter().any(same)) {
            bad.push(format!("{} Ø{} {}", &r["part"], &r["size"], &r["fit"]));
        }
    }
    none("making.inspection", q, "sizes", &bad, 3).basis(basis).note(format!(
        "{} lines for {} fits on the sheets, first line: {}. A machinist has not reviewed it.",
        plan.len(),
        fits.len(),
        &plan[0]["what"]
    ))
}

/// Each ball screw needs a line in the drawing, and an end that the nut of the bearing can pass over.
fn screw_ends(d: &Design) -> Finding {
    let n = d.rows("Stages/stageparts.csv").iter().filter(|r| &r["role"] == "nut").count() as f64;
    let mut good = 0.0;
    for r in d.rows_if("Stages/ball_screws.csv").iter().flat_map(|t| t.iter()) {
        let c = re(r"^M([\d.]+)x([\d.]+)").captures(&r["thread"]).expect("fine thread").extract::<2>().1.map(num);
        let core = c[0] - 1.0825 * c[1]; // inside of the nut, ISO 724
        let whole: f64 =
            ["B_end", "C_fine_thread", "D_journal", "E_screw_thread", "F_free_journal"].iter().map(|k| r.f(k)).sum();
        if r.f("end_h6") < core
            && (whole - r.f("A_whole")).abs() < 0.05
            && r.f("D_journal") >= 2.0 * r.f("journal_h6") - 2.0
        {
            good += r.f("pieces");
        }
    }
    let gone = if d.exists("Stages/ball_screws.pdf") { n - good } else { n };
    let q = "Ball screws without a drawing, or with an end that cannot be fitted";
    most("making.screw_ends", q, gone, "screws", 0.0)
        .worst("Stages/")
        .basis("the nut of the bearing must pass over the end for the pulley")
}

/// The plate under a guide rail is thinner than the drive with its rail. Every bracket screw of a drive made here must meet that plate, away from its edges.
fn plate_screws(d: &Design) -> Finding {
    type Box3 = (Vec<f64>, Vec<f64>); // lowest and highest corner
    let mut plates: HashMap<Pair, Vec<Box3>> = HashMap::new();
    for r in d.rows("Stages/stageparts.csv").iter().filter(|r| &r["role"] == "rail" && !r["at"].is_empty()) {
        let k = (r["axis"].into(), r["item"].into());
        plates.entry(k).or_default().push((numbers(&r["at"], &[' ']), numbers(&r["size"], &['x'])));
    }
    let (mut bad, mut n) = (BTreeSet::new(), 0);
    for r in d.rows("Stages/fixings.csv").iter() {
        let k = axis(&r["along"]);
        for side in ["clear_part", "thread_part"] {
            let name = r[side].split(" with ").next().unwrap();
            let Some(item) = name.strip_prefix("rail of ") else { continue };
            let Some(boxes) = plates.get(&(r["axis"].into(), item.into())) else { continue };
            n += 1;
            let edge = r.f("M") / 2.0 + 0.95 - 0.06; // half the screw and a wall
            let c = r.xyz();
            let inside = |(lo, size): &(Vec<f64>, Vec<f64>)| {
                beside(k).iter().all(|&i| lo[i] + edge <= c[i] && c[i] <= lo[i] + size[i] - edge)
            };
            if !boxes.iter().any(inside) {
                bad.insert(format!("{} {}", &r["axis"], &r["joint"]));
            }
        }
    }
    let q = "Bracket screws that miss the plate under the guide rail or cut its edge";
    let all: Vec<String> = bad.into_iter().collect();
    most("making.plate_screws", q, (n > 0).then_some(all.len() as f64), "screws", 0.0)
        .worst(all.iter().take(4).cloned().collect::<Vec<_>>().join(", "))
        .basis("Stages/fixings.csv against Stages/stageparts.csv, half the screw and 0.95 mm of wall from every edge")
        .note(format!("{n} screw ends in {} drives", plates.len()))
}

/// The idler of a belt loop fills its room. It needs a pin in a bracket, and no screw may stand where it turns. One bracket has its screws along the belt, so that shims can set the tension.
fn idlers(d: &Design) -> Finding {
    let all = d.json("Stages/shapes.json");
    let pins: Vec<Vec<f64>> = (all.as_object().unwrap().values())
        .flat_map(|s| array(&s["holes"]))
        .filter(|h| text(&h[0]) == "pin")
        .map(floats)
        .collect();
    let mut mine: HashMap<Pair, HashSet<String>> = HashMap::new();
    for a in d.rows("Stages/adapters.csv").iter().filter(|a| &a["role"] == "pulley block") {
        mine.entry((a["axis"].into(), a["item"].into())).or_default().insert(a["no"].into());
    }
    let screws = d.rows("Stages/fixings.csv");
    let (mut bad, mut n) = (vec![], 0);
    for r in array(&d.json("data/stages.json")) {
        let name = format!("{} {}", text(&r["axis"]), text(&r["item"]));
        let along = r["_k"].as_u64().unwrap() as usize;
        if let Some(own) = mine.get(&(text(&r["axis"]).into(), text(&r["item"]).into())) {
            let holds = |f: &Row| own.contains(&f["clear_part"]) || own.contains(&f["thread_part"]);
            if !screws.iter().any(|f| axis(&f["along"]) == along && holds(f)) {
                bad.push(format!("{name}: no place for shims to set the tension"));
            }
        }
        for s in array(&r["_solids"]).iter().filter(|s| text(&s["role"]) == "pulley block") {
            n += 1;
            let (lo, hi) = (three(&floats(&s["lo"])), three(&floats(&s["hi"])));
            let k = (1..3).fold(0, |k, i| if hi[i] - lo[i] < hi[k] - lo[k] { i } else { k });
            let on = pins.iter().find(|h| {
                h[4] == k as f64
                    && (h[1 + k] - lo[k]).abs().min((h[1 + k] - hi[k]).abs()) < 0.1
                    && beside(k).iter().all(|&i| (h[1 + i] - (lo[i] + hi[i]) / 2.0).abs() < 0.1)
            });
            if on.is_none_or(|h| h[7] < 7.5) {
                bad.push(format!("{name}: no pin"));
            }
            for f in screws.iter().filter(|f| &f["machine"] == text(&r["machine"])) {
                let (j, p) = (axis(&f["along"]), f.xyz());
                let ends = [-f.f("clear_mm") - f.f("sunk_mm"), f.f("thread_mm")].map(|v| p[j] + f.f("into") * v);
                let (a, b) = (ends[0].min(ends[1]), ends[0].max(ends[1]));
                if a < hi[j] - 0.5 && b > lo[j] + 0.5 && through(&(lo, hi), &p, j) {
                    bad.push(format!("{name}: a screw in the pulley"));
                }
            }
        }
    }
    let q = "Belt idlers without a pin, with a screw where they turn or without a way to set the tension";
    most("making.idlers", q, bad.len() as f64, "idlers", 0.0)
        .worst(once(&bad))
        .basis("Stages/shapes.json and Stages/fixings.csv against the idlers in data/stages.json")
        .note(format!("{n} idlers"))
}

/// A screw as the twist check needs it: place, thread size, direction.
type Screw = ([f64; 3], f64, usize);

/// Factor of safety of a group of screws against the moment about each axis, Nmm.
fn carries(screws: &[Screw], turn: [f64; 3]) -> f64 {
    let pull = |m: f64| match m as i32 {
        3 => 1700.0,
        4 => 3000.0,
        5 => 4800.0,
        6 => 6800.0,
        _ => 700.0,
    }; // N, 8.8 in aluminium
    let g: Vec<f64> = screws.iter().map(|s| pull(s.1)).collect();
    let count = |k: usize| screws.iter().filter(|s| s.2 == k).count();
    let k = (1..3).fold(0, |k, i| if count(i) > count(k) { i } else { k }); // the screws pull along this axis
    let sum: f64 = g.iter().sum();
    let c: [f64; 3] = std::array::from_fn(|i| g.iter().zip(screws).map(|(w, s)| w * s.0[i]).sum::<f64>() / sum);
    let flat = |s: &Screw, i: usize| if i == k { 0.0 } else { s.0[i] - c[i] };
    let far = |s: &Screw| (0..3).map(|i| flat(s, i).powi(2)).sum::<f64>().sqrt();
    let twist = 0.15 * g.iter().zip(screws).map(|(w, s)| w * far(s)).sum::<f64>(); // friction against the twist
    let mut used = turn[k] / twist.max(1.0);
    for i in beside(k) {
        let o = 3 - i - k; // the pull of the screws against the tilt, 5 mm of metal beyond them
        used += turn[i] / g.iter().zip(screws).map(|(w, s)| w * (flat(s, o).abs() + 5.0)).sum::<f64>();
    }
    1.0 / used.max(1e-3)
}

/// The moment on a drive goes through the screws of its own brackets. Friction under them, two pins or glue must carry it. Screws of other brackets on the same part do not help.
fn twist(d: &Design) -> Finding {
    type Three = (String, String, String);
    let adapters = d.rows("Stages/adapters.csv");
    let role: HashMap<&str, &str> =
        adapters.iter().map(|r| (&r["no"], &r["role"])).filter(|r| !r.0.is_empty()).collect();
    let glued = d.rows("Stages/glued.csv");
    let held: HashSet<[&str; 3]> = glued.iter().map(|r| [&r["axis"], &r["item"], &r["side"]]).collect();
    let all = d.json("Stages/shapes.json");
    // screws of the study that hold a bracket: they are holes of the bracket, not lines of the table
    let mut planned: HashMap<Three, Vec<Screw>> = HashMap::new();
    for a in adapters.iter() {
        for h in array(&all[&a["no"]]["holes"]) {
            if ["head", "sunk", "thread"].contains(&text(&h[0])) {
                let v = floats(h);
                let k = (a["axis"].into(), a["item"].into(), a["role"].into());
                planned.entry(k).or_default().push(([v[1], v[2], v[3]], v[6], v[4] as usize));
            }
        }
    }
    // axis across, axis of the face, axis of travel: pitch, yaw and roll turn about them
    let mut way: HashMap<Pair, [usize; 3]> = HashMap::new();
    for r in array(&d.json("data/stages.json")) {
        for s in array(&r["_solids"]).iter().filter(|s| text(&s["role"]) == "carriage") {
            if let Some(face) = s["faces"][0][0].as_u64().map(|f| f as usize) {
                let k = r["_k"].as_u64().unwrap() as usize;
                way.insert((text(&r["axis"]).into(), text(&r["item"]).into()), [3 - face - k, face, k]);
            }
        }
    }
    let fixings = d.rows("Stages/fixings.csv");
    let (mut worst, mut bad, mut n) = (99.0f64, vec![], 0);
    for q in d.rows("Stages/moments.csv").iter() {
        let (axis_, item) = (&q["axis"], &q["item"]);
        let mut turn = [0.0; 3];
        for (i, c) in way[&(axis_.into(), item.into())].into_iter().zip(["pitch_Nm", "yaw_Nm", "roll_Nm"]) {
            turn[i] = q.f(c) * 1000.0;
        }
        let mine: Vec<&Row> = fixings.iter().filter(|r| &r["axis"] == axis_ && &r["item"] == item).collect();
        for what in ["carriage", "unit", "rail"] {
            let me = format!("{what} of {item}");
            let mut body: Vec<Screw> = vec![];
            let mut machine = planned.get(&(axis_.into(), item.into(), what.into())).cloned().unwrap_or_default();
            for r in &mine {
                let both = format!("{}+{}", &r["clear_part"], &r["thread_part"]);
                let names: Vec<&str> = re(r" with |\+").split(&both).collect();
                let screw = (r.xyz(), r.f("M"), axis(&r["along"]));
                let of_me = names.contains(&me.as_str());
                if of_me {
                    body.push(screw);
                }
                let other = names.iter().any(|v| role.get(v).is_some_and(|x| *x != what)); // a bracket of the motor hangs on this one
                if (of_me || names.iter().any(|v| role.get(v) == Some(&what))) && &r["joint"] != "body" && !other {
                    machine.push(screw);
                }
            }
            for (side, screws) in [("body", body), ("machine", machine)] {
                let glue: &[&str] = if side == "machine" { &["direct", side, "piece"] } else { &["direct", side] };
                if screws.is_empty() || glue.iter().any(|v| held.contains(&[axis_, item, *v])) {
                    continue;
                }
                n += 1;
                let v = carries(&screws, turn);
                worst = worst.min(v);
                if v < 1.4 {
                    bad.push((v, format!("{axis_} {me} ({side})")));
                }
            }
        }
    }
    bad.sort_by(|a, b| a.0.total_cmp(&b.0));
    let names: Vec<String> = bad.into_iter().map(|b| b.1).collect();
    let n_bad = (n > 0).then_some(names.len() as f64);
    most("making.twist", "Drives whose own bracket screws cannot carry their moment", n_bad, "joints", 0.0)
        .worst(once(&names))
        .basis("Stages/moments.csv against the places in Stages/fixings.csv, friction 0.15 against twist, the pull of the screws against tilt, factor 1.4, without joints that have pins or glue")
        .note(format!("{n} joints, lowest factor {worst:.1}"))
}

/// The planner writes every joint for which it found no screws into a list, and goes on. Nobody may forget that list.
fn open_joints(d: &Design) -> Finding {
    let list = if d.exists("data/open_joints.txt") { d.text("data/open_joints.txt") } else { String::new() };
    let bad: Vec<String> = (list.lines())
        .filter(|l| !l.trim().is_empty() && !l.starts_with('#'))
        .map(|l| l.split(" | ").take(3).collect::<Vec<_>>().join(" "))
        .collect();
    let q = "Joints of brackets without a way to screw, clamp or glue them";
    most("making.open_joints", q, bad.len() as f64, "joints", 0.0)
        .worst(once(&bad))
        .basis("data/open_joints.txt, written by src/fixings.py")
}

/// Is there metal above the head of a screw at p, on side s of axis k, nearer than need?
fn shut(boxes: &[Box3], p: &[f64; 3], k: usize, s: f64, need: f64) -> bool {
    boxes.iter().any(|b| {
        let (a, e) = if s > 0.0 { (b.0[k] - p[k], b.1[k] - p[k]) } else { (p[k] - b.1[k], p[k] - b.0[k]) };
        through(b, p, k) && e > 0.6 && a < need
    })
}

/// The boxes of a machine by name and by number, each with all others that are milled from the same block.
fn bodies(d: &Design, m: &str, q: &Value) -> HashMap<String, Vec<Box3>> {
    let parts = array(&q["parts"]);
    let mut alone: HashMap<&str, Box3> = HashMap::new();
    for p in parts {
        let (c, s) = (floats(&p["centre"]), floats(&p["size"]));
        alone.insert(
            text(&p["id"]),
            (std::array::from_fn(|i| c[i] - s[i] / 2.0), std::array::from_fn(|i| c[i] + s[i] / 2.0)),
        );
    }
    let mut one: Vec<Vec<String>> = (d.rows(&format!("Machines/{m}/parts.csv")).iter())
        .filter(|r| &r["make"] == "MAKE")
        .map(|r| r["ids"].split_whitespace().map(String::from).collect())
        .collect();
    for r in d.rows(&format!("Machines/{m}/joints.csv")).iter().filter(|r| &r["type"] == "one piece") {
        let named = |p: &&Value| [&r["name_a"], &r["name_b"]].contains(&text(&p["name"]));
        one.push(parts.iter().filter(named).map(|p| text(&p["id"]).to_string()).collect());
    }
    let mut block: HashMap<String, BTreeSet<String>> =
        alone.keys().map(|i| (i.to_string(), BTreeSet::from([i.to_string()]))).collect();
    for ids in one {
        let whole: BTreeSet<String> = ids.iter().filter_map(|i| block.get(i)).flatten().cloned().collect();
        for i in &whole {
            block.insert(i.clone(), whole.clone());
        }
    }
    let mut out: HashMap<String, Vec<Box3>> = alone.iter().map(|(i, b)| (format!("id {i}"), vec![*b])).collect();
    for p in parts {
        let all = block[text(&p["id"])].iter().map(|i| alone[i.as_str()]);
        out.entry(text(&p["name"]).into()).or_default().extend(all);
    }
    out
}

/// A screw goes in head last. From the top of its head outwards there may be no metal of its own part for the length of the screw and a short key.
fn way_in(d: &Design) -> Finding {
    let shape = shapes(d);
    let mut own: HashMap<Pair, Vec<Box3>> = HashMap::new();
    let made = ["rail", "nut", "fixed block", "free block", "pulley block"];
    for r in d.rows("Stages/stageparts.csv").iter().filter(|r| !r["at"].is_empty() && made.contains(&&r["role"])) {
        let (lo, size) = (three(&numbers(&r["at"], &[' '])), numbers(&r["size"], &['x']));
        let k = (r["axis"].into(), format!("{} of {}", &r["role"], &r["item"]));
        own.entry(k).or_default().push((lo, std::array::from_fn(|i| lo[i] + size[i])));
    }
    let source = d.json("data/source.json");
    let machines: HashMap<&str, HashMap<String, Vec<Box3>>> =
        source.as_object().unwrap().iter().map(|(m, q)| (m.as_str(), bodies(d, m, q))).collect();
    let (mut bad, mut n) = (vec![], 0);
    for r in d.rows("Stages/fixings.csv").iter() {
        let (k, into) = (axis(&r["along"]), r.f("into"));
        let mut boxes: Vec<Box3> = vec![];
        for no in re(r" with |\+").split(&r["clear_part"]) {
            let there = [
                shape.get(no),
                own.get(&(r["axis"].into(), no.into())),
                machines.get(&r["machine"]).and_then(|p| p.get(no)),
            ];
            boxes.extend(there.into_iter().flatten().find(|b| !b.is_empty()).into_iter().flatten());
        }
        if boxes.is_empty() {
            continue;
        }
        n += 1;
        let mut p = r.xyz();
        p[k] -= into * (r.f("clear_mm") + r.f("sunk_mm"));
        if shut(&boxes, &p, k, -into, r.f("length") + 20.0) {
            bad.push(format!("{} {}", &r["axis"], &r["clear_part"]));
        }
    }
    for (m, f) in d.of_machines(r"^screws\.csv$") {
        let parts = d.rows(&format!("Machines/{m}/parts.csv"));
        let ids: HashMap<&str, &str> = parts.iter().map(|r| (&r["no"], &r["ids"])).collect();
        // a bought part brings its own holes. Where a real drive or its bracket stands in the place of the drawn part, that part's box says nothing: build_order proves these
        for r in d.rows(&f).iter().filter(|r| &r["style"] != "vendor flange" && r["replaced"].is_empty()) {
            n += 1;
            let body = machines.get(m.as_str());
            let boxes: Vec<Box3> = (ids.get(&r["head_item"]).unwrap_or(&"").split_whitespace())
                .filter_map(|i| body.and_then(|b| b.get(&format!("id {i}"))))
                .flatten()
                .copied()
                .collect();
            if shut(&boxes, &r.xyz(), axis(&r["axis"]), r.f("driver_side"), r.f("L") + 20.0) {
                bad.push(format!("{m} {}", &r["joint"]));
            }
        }
    }
    let q = "Screws whose head lies under metal of its own part, so nobody can put them in";
    most("making.way_in", q, (n > 0).then_some(bad.len() as f64), "screws", 0.0)
        .worst(once(&bad))
        .basis("Stages/fixings.csv and Machines/*/screws.csv against the boxes of each part, length of the screw and 20 mm for the key")
        .note(format!("{n} screws"))
}

fn finish(d: &Design) -> Finding {
    let mut bad = vec![];
    for (_, f) in d.of_machines(r"^parts\.csv$") {
        let bare = |p: &&Row| &p["make"] == "MAKE" && p["finish"].trim().is_empty();
        bad.extend(d.rows(&f).iter().filter(bare).map(|p| p["name"].to_string()));
    }
    none("making.finish_named", "Made parts without a surface finish", "parts", &bad, 3).basis("parts.csv")
}

/// Every made part of a machine and of the frame must be on the list of pieces to order.
fn cut_list(d: &Design) -> Finding {
    let list = d.rows_if("Parts/cut_list.csv").filter(|t| !t.is_empty());
    let on: HashSet<String> = (list.iter().flat_map(|t| t.iter()))
        .flat_map(|r| r["for"].split(';').map(|w| w.trim().split('/').next().unwrap().to_string()).collect::<Vec<_>>())
        .collect();
    let light = d.rows("Frame/light.csv");
    let made = |r: &&Row| &r["make"] == "MAKE" && r.f("kg") != 0.0;
    let mut need = vec![];
    for (m, f) in d.of_machines(r"^parts\.csv$") {
        need.extend(d.rows(&f).iter().filter(made).map(|r| format!("{m} {}", &r["no"])));
    }
    let frame = d.rows("Frame/parts.csv");
    let heavy = frame.iter().filter(made).filter(|r| !light.iter().any(|l| l["no"] == r["no"]));
    need.extend(heavy.map(|r| format!("Frame {}", &r["no"])));
    let gone: Vec<String> = need.into_iter().filter(|n| !on.contains(n)).collect();
    none("making.cut_list", "Made parts that are not on the cut list", "parts", &gone, 4)
        .basis("Parts/cut_list.csv")
        .note(match &list {
            Some(t) => format!("{} lines, {} pieces", t.len(), t.iter().map(|r| r.f("pieces")).sum::<f64>()),
            None => "metal cannot be ordered by weight".into(),
        })
}

/// The lists of the shared frame against its model: every line is a body, every screw meets a hole on both sides, every program belongs to a part that is still made.
fn frame_lists(d: &Design) -> Finding {
    let mut source: BTreeSet<String> = (array(&d.json("data/frame_source.json")).iter())
        .map(|r| r[9].as_str().map_or_else(|| r[9].to_string(), String::from))
        .collect();
    source.insert("B001".into());
    let (light, parts) = (d.rows("Frame/light.csv"), d.rows("Frame/parts.csv"));
    let light: HashMap<&str, &Row> = light.iter().map(|r| (&r["no"], r)).collect();
    let mut bad = vec![];
    for r in parts.iter() {
        if r["ids"].split_whitespace().any(|i| !source.contains(i)) {
            bad.push(format!("Frame {} is not in the model", &r["no"]));
        }
        if light.get(&r["no"]).is_some_and(|l| (r.f("kg") - l.f("kg")).abs() > 0.02) {
            bad.push(format!("Frame {} is still listed as the solid part", &r["no"]));
        }
    }
    let listed: HashSet<&str> = parts.iter().flat_map(|r| r["ids"].split_whitespace()).collect();
    let bare = source.iter().filter(|i| *i != "B001" && !listed.contains(i.as_str()));
    bad.extend(bare.map(|i| format!("Frame {i} has no line")));
    let holes = d.rows("Frame/holes.csv");
    for q in d.rows("Frame/screws.csv").iter() {
        let p = q.xyz();
        for end in ["head_part", "thread_part"] {
            let meets = |h: &Row| {
                let at = h.xyz();
                h["part"] == q[end]
                    && h["joint"] == q["joint"]
                    && h["axis"] == q["axis"]
                    && beside(axis(&q["axis"])).iter().all(|&i| (at[i] - p[i]).abs() < 0.21)
            };
            if !holes.iter().any(meets) {
                bad.push(format!("{}: no hole for a screw in part {}", &q["joint"], &q[end]));
            }
        }
    }
    let mut size: HashMap<Pair, String> = HashMap::new();
    let mut files = d.of_machines(r"^parts\.csv$");
    files.push(("Frame".into(), "Frame/parts.csv".into()));
    for (m, f) in files {
        for r in d.rows(&f).iter().filter(|r| &r["make"] == "MAKE" && !(m == "Frame" && light.contains_key(&r["no"]))) {
            size.insert((m.clone(), r["no"].into()), r["size"].into());
        }
    }
    let by_hand = d.rows("Programs/by_hand.csv");
    let programs = d.rows("Programs/index.csv");
    for r in programs.iter() {
        if &r["machine"] == "Jigs" && by_hand.iter().any(|j| j["jig"] == r["part"]) {
            continue;
        }
        let whole = r["part"].split('-').next().unwrap(); // 001-2 is piece 2 of the welded part 001
        let block = size.get(&(r["machine"].into(), whole.into()));
        if block.is_none_or(|b| !r["part"].contains('-') && *b != r["block"]) {
            bad.push(format!("program {} belongs to no part of that size", &r["program"]));
        }
    }
    let q = "Frame parts, screws and programs that do not fit the model";
    none("making.frame_lists", q, "faults", &bad, 3)
        .basis("data/frame_source.json against Frame/*.csv and Programs/index.csv")
        .note(format!(
            "{} parts, {} of them tubes and ribbed sheets, {} programs",
            parts.len(),
            light.len(),
            programs.len()
        ))
}

/// Drilling programs against the travel of the mill. The numbers are measured in the programs by their reader.
fn travel(d: &Design) -> Finding {
    let index = d.rows("Programs/index.csv");
    let q = "Drilling programs that leave the travel of the mill or drill a bar that stands too high";
    let basis = "table travel 1000 x 500 mm of the mill in inputs/prices.csv; 400 mm of height is an assumption, to be measured on the mill";
    if !index.first().is_some_and(|r| r.has("travel_mm")) {
        let old = "Programs/index.csv is older than the check. Run src/programs.py";
        return missing("making.travel", q, basis, old);
    }
    let mut bad = vec![];
    for r in index.iter() {
        let v = numbers(&r["travel_mm"], &['x']);
        let far = v.first().is_some_and(|x| *x > 1000.0) || v.get(1).is_some_and(|y| *y > 500.0);
        if far || r.f("height_mm") > 400.0 || r["note"].contains("NO REACH") || r["note"].contains("too deep") {
            bad.push(format!("{} {} mm, {} mm high", &r["program"], &r["travel_mm"], &r["height_mm"]));
        }
    }
    let shared = index.iter().filter(|r| !["", "1 of 1"].contains(&&r["set_up"])).count();
    let hand = d.rows("Programs/by_hand.csv");
    let jig = hand.iter().filter(|r| &r["how"] == "jig").count();
    none("making.travel", q, "programs", &bad, 3).basis(basis).note(format!(
        "{} programs, {shared} of them share a side with others. {} holes are drilled by hand, {jig} of them with a jig",
        index.len(),
        hand.len()
    ))
}

/// A screw that turns in two threads at once locks before it clamps. Each thread of a bracket screw must lie in one body.
fn double_threads(d: &Design) -> Finding {
    let shape = shapes(d);
    let adapters = d.rows("Stages/adapters.csv");
    let (mut bad, mut n) = (vec![], 0);
    for r in d.rows("Stages/fixings.csv").iter() {
        n += 1;
        let (k, p) = (axis(&r["along"]), r.xyz());
        let end = p[k] + r.f("into") * r.f("thread_mm");
        let (a, b) = (p[k].min(end), p[k].max(end));
        let into = r["thread_part"].split(" with J").next().unwrap();
        let spacer = r["thread_part"].contains(" with J");
        let named: Vec<String> = re(r"J\d+").find_iter(&r["thread_part"]).map(|m| m.as_str().into()).collect();
        for x in adapters.iter().filter(|x| x["machine"] == r["machine"]) {
            let Some(boxes) = shape.get(&x["no"]) else { continue };
            let hit = boxes.iter().any(|q| through(q, &p, k) && b.min(q.1[k]) - a.max(q.0[k]) > 0.5);
            if hit && (spacer || !named.iter().any(|v| *v == x["no"])) {
                bad.push(format!("{} {}: {} and {into}", &r["axis"], &r["item"], &x["no"]));
            }
        }
    }
    let q = "Bracket screws whose thread runs through two parts";
    none("making.double_threads", q, "screws", &bad, 1)
        .basis("Stages/fixings.csv against the bodies in Stages/shapes.json")
        .note(format!("{n} screws"))
}

/// Two made pieces never fill the same space. Pieces of the same drive count as one for the search of collisions, so it does not see this.
fn pieces_apart(d: &Design) -> Finding {
    struct Piece {
        no: String,
        add: Vec<Box3>,
        cut: Vec<Box3>,
    }
    let adapters = d.rows("Stages/adapters.csv");
    let place: HashMap<&str, &str> = adapters.iter().map(|r| (&r["no"], &r["machine"])).collect();
    let sorted = |v: &Value| {
        let (a, b) = six(v);
        (std::array::from_fn(|i| a[i].min(b[i])), std::array::from_fn(|i| a[i].max(b[i])))
    };
    let mut by: BTreeMap<&str, Vec<Piece>> = BTreeMap::new();
    for (no, s) in d.json("Stages/shapes.json").as_object().unwrap() {
        let of = |k: &str| array(&s[k]).iter().map(sorted).collect();
        by.entry(place[no.as_str()]).or_default().push(Piece { no: no.clone(), add: of("add"), cut: of("cut") });
    }
    let same_space = |a: &Piece, b: &Piece| {
        a.add.iter().any(|p| {
            b.add.iter().any(|r| {
                let lo: [f64; 3] = std::array::from_fn(|i| p.0[i].max(r.0[i]));
                let hi: [f64; 3] = std::array::from_fn(|i| p.1[i].min(r.1[i]));
                let size: [f64; 3] = std::array::from_fn(|i| hi[i] - lo[i]);
                // one of them may be cut out there
                let hole = |c: &Box3| (0..3).all(|i| c.0[i] <= lo[i] + 0.1 && c.1[i] >= hi[i] - 0.1);
                size.iter().all(|v| *v >= 0.1)
                    && size.iter().product::<f64>() >= 1.0
                    && !a.cut.iter().chain(&b.cut).any(hole)
            })
        })
    };
    let (mut bad, mut n) = (vec![], 0);
    for (m, pieces) in &by {
        for (i, a) in pieces.iter().enumerate() {
            for b in &pieces[i + 1..] {
                n += 1;
                if same_space(a, b) {
                    bad.push(format!("{m}: {} and {}", a.no, b.no));
                }
            }
        }
    }
    most("making.pieces_apart", "Pairs of brackets that fill the same space", bad.len() as f64, "pairs", 0.0)
        .worst(once(&bad))
        .basis("Stages/shapes.json")
        .note(format!("{n} pairs compared, each on its own machine and in the place where it is screwed on"))
}

/// A screw through a part and the spacer plate under it must have its head on the part. A head that is sunk into the plate holds the plate and nothing else.
fn held_parts(d: &Design) -> Finding {
    let shape = shapes(d);
    let (mut bad, mut n) = (vec![], 0);
    for r in d.rows("Stages/fixings.csv").iter() {
        let no = r["thread_part"].split_once(" with ").map_or("", |x| x.1);
        let Some(boxes) = shape.get(no) else { continue };
        n += 1;
        let (k, p) = (axis(&r["along"]), r.xyz());
        let plate = boxes.iter().filter(|q| through(q, &p, k)).map(|q| q.1[k] - q.0[k]).fold(0.0, f64::max);
        let clear = r.f("clear_mm");
        if clear - plate < 2.5 {
            bad.push(format!("{} {}: {no} is {plate:.1} mm, head at {clear:.1} mm", &r["axis"], &r["clear_part"]));
        }
    }
    none("making.held_parts", "Screws whose head sits in the spacer plate and not on the part", "screws", &bad, 1)
        .basis("Stages/fixings.csv against the bodies in Stages/shapes.json, 2.5 mm of the part under each head")
        .note(format!("{n} screws go through a spacer plate"))
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = vec![grip(d), bores(d), pairs(d)];
    out.extend(tapping(d));
    out.extend([drawings(d), drawn(d), screw_ends(d), finish(d), cut_list(d), lathe_steps(d), inspection(d)]);
    out.extend([frame_lists(d), travel(d), double_threads(d), held_parts(d), plate_screws(d), way_in(d)]);
    out.extend([open_joints(d), idlers(d), twist(d), pieces_apart(d)]);
    out
}
