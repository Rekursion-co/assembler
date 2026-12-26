//! Whole runs: the real control program of design/Control drives the simulated factory, and the judges look at what happened.
//!
//! Three scenes: every machine alone runs its own list, all machines start at the same moment, one product goes through the
//! whole line. physics/scene.py plays them, because the control program is written in Python. Judged is here.

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::Mutex;
use std::sync::atomic::{AtomicUsize, Ordering};

use serde_json::{Value, json};

use crate::judge::{Finding, Status, Worst, least, most, none};
use crate::models::Model;
use crate::physics::values::Values;
use crate::table::{Design, array, text};

const LIQUID: f64 = 217.0; // °C, SAC305
const HOT: f64 = 60.0; // °C, the limit that inputs/recipes.csv gives for the tray and the next machine
const TOGETHER_S: f64 = 90.0; // the crowded beginning, later most machines have finished

/// The library that Python loads: built together with this program.
pub fn built() -> Option<PathBuf> {
    if let Some(p) = std::env::var_os("FACTORY_LIB") {
        return Some(p.into());
    }
    let name = format!("{}factory{}", std::env::consts::DLL_PREFIX, std::env::consts::DLL_SUFFIX);
    let me = std::env::current_exe().expect("own path");
    me.ancestors().skip(1).map(|p| p.join(&name)).find(|p| p.exists())
}

fn library() -> PathBuf {
    built().expect("the library of the factory is missing: cargo build --release")
}

/// PYTHON, or the usual names.
pub fn python() -> String {
    std::env::var("PYTHON").unwrap_or_else(|_| if cfg!(windows) { "python" } else { "python3" }.into())
}

/// Plays one scene and gives its report.
pub fn play(root: &Path, options: &Value) -> Result<Value, String> {
    static NEXT: AtomicUsize = AtomicUsize::new(0);
    let n = NEXT.fetch_add(1, Ordering::Relaxed);
    let report = std::env::temp_dir().join(format!("scene-{}-{n}.json", std::process::id()));
    let out = Command::new(python())
        .args(["-B", "physics/scene.py", &options.to_string()])
        .arg(&report)
        .current_dir(root)
        .env("FACTORY_LIB", library())
        .env("PYTHONIOENCODING", "utf-8")
        .env("OPENBLAS_NUM_THREADS", "1")
        .output()
        .map_err(|e| format!("{} does not start: {e}", python()))?;
    let made = std::fs::read_to_string(&report);
    let _ = std::fs::remove_file(&report);
    if !out.status.success() {
        let why = String::from_utf8_lossy(&out.stderr);
        return Err(why.lines().rev().take(12).collect::<Vec<_>>().into_iter().rev().collect::<Vec<_>>().join("\n"));
    }
    serde_json::from_str(&made.map_err(|e| e.to_string())?).map_err(|e| e.to_string())
}

/// Works through a list side by side and keeps its order.
pub fn side_by_side<T: Sync, R: Send>(list: &[T], workers: usize, work: impl Fn(&T) -> R + Sync) -> Vec<R> {
    let next = AtomicUsize::new(0);
    let done: Mutex<BTreeMap<usize, R>> = Mutex::default();
    std::thread::scope(|s| {
        for _ in 0..workers.min(list.len()) {
            s.spawn(|| {
                while let Some(x) = list.get(next.fetch_add(1, Ordering::Relaxed)) {
                    let i = (x as *const T as usize - list.as_ptr() as usize) / size_of::<T>().max(1);
                    let r = work(x);
                    done.lock().unwrap().insert(i, r);
                }
            });
        }
    });
    done.into_inner().unwrap().into_values().collect()
}

pub fn workers() -> usize {
    std::thread::available_parallelism().map_or(2, |n| (n.get() / 2).clamp(2, 8))
}

/// What the judges found in the reports of one scene.
struct Bench<'a> {
    name: &'a str,
    how: &'a str,
    all: &'a [(String, Value)],
}

impl Bench<'_> {
    fn id(&self, what: &str) -> String {
        format!("{}.{what}", self.name)
    }

    /// Looks through one list of all reports for the worst value.
    fn worst(&self, list: &str, mut worst: Worst, value: impl Fn(&Value) -> Option<(f64, String)>) -> Worst {
        for x in self.all.iter().flat_map(|r| array(&r.1[list])) {
            if let Some((v, at)) = value(x) {
                worst.see(v, at);
            }
        }
        worst
    }
}

fn f(v: &Value, key: &str) -> f64 {
    v[key].as_f64().unwrap_or(f64::NAN)
}

fn name(v: &Value, key: &str) -> String {
    text(&v[key]).to_string()
}

/// Everything that a run must not do, whatever the scene.
fn judge(d: &Design, b: &Bench) -> Vec<Finding> {
    let mut stopped: Vec<String> = vec![];
    for (scene, r) in b.all {
        stopped.extend(r["stops"].as_object().into_iter().flatten().map(|(m, why)| format!("{m}: {}", text(why))));
        if b.name != "together" {
            stopped.extend(array(&r["open"]).iter().map(|o| text(o).to_string()));
            if r["done"] != json!(true) && stopped.is_empty() {
                stopped.push(format!("{scene}: not finished"));
            }
        }
    }
    let motor = |key: &'static str| move |m: &Value| Some((f(m, key), name(m, "axis")));
    let used = b.worst("motors", Worst::most(), motor("used"));
    let off = b.worst("motors", Worst::most(), motor("off"));
    let warm = b.worst("motors", Worst::most(), |m| {
        Some((
            f(m, "wind") / f(m, "limit"),
            format!("{}, winding {:.0} °C, body {:.0} °C", name(m, "axis"), f(m, "wind"), f(m, "body")),
        ))
    });
    let step = |v: &Value| v["servo"] == json!(false);
    let volts = b.worst("supplies", Worst::least(), |u| step(u).then(|| (f(u, "least"), name(u, "name"))));
    let over = b.worst("supplies", Worst::most(), |u| Some((f(u, "over_s"), name(u, "name"))));
    let (mut amps, mut phase) = (Worst::most(), Worst::most());
    for (_, r) in b.all {
        r["amps24"].as_object().into_iter().flatten().for_each(|(s, a)| amps.see(a.as_f64().unwrap(), s));
        array(&r["phase_A"])
            .iter()
            .enumerate()
            .for_each(|(i, a)| phase.see(a.as_f64().unwrap(), format!("L{}", i + 1)));
    }
    let held = b.worst("vacuum", Worst::least(), |v| (f(v, "held") > 0.0).then(|| (f(v, "least"), name(v, "machine"))));
    let small = b.worst("small", Worst::most(), |q| {
        Some((f(q, "warm"), format!("{}, {:.0} s driven", name(q, "drive"), f(q, "driven"))))
    });
    let first_hz = Values::new(d, "bad").get("machine.first_Hz");
    let mut shaken = Worst::most();
    for (_, r) in b.all {
        for (m, a) in r["shaken_mm_s2"].as_object().into_iter().flatten() {
            shaken.see(a.as_f64().unwrap() / (std::f64::consts::TAU * first_hz).powi(2), m);
        }
    }
    let mut out = vec![
        none(&b.id("finished"), "Machines that stop or do not reach the end of their list", "machines", &stopped, 3)
            .basis(b.how),
        most(&b.id("torque"), "Largest share of its torque that a motor needs", used.value(), "x", 1.0)
            .worst(used.at)
            .basis("likely values. physics.torque_sure asks the same with unlucky ones"),
        most(&b.id("place"), "Largest difference between where a load is and where its motor reports it", off.value(), "mm", 0.02)
            .worst(off.at)
            .basis("a loose coupling. The drives cannot see it, only a camera or a home switch can"),
        most(&b.id("winding"), "Temperature of the warmest winding over the limit of its class", warm.value(), "x", 0.9)
            .worst(warm.at)
            .basis("copper and iron losses, two bodies, 30 °C in the room"),
        least(&b.id("volts"), "Lowest voltage at the step drives", volts.value(), "V", 43.2)
            .worst(volts.at)
            .basis("48 V less 10 %. Below it the torque curves of the makers do not hold"),
        most(&b.id("overload"), "Longest time in which a 48 V supply is asked for more than it gives", over.value(), "s", 1.0)
            .worst(over.at)
            .basis("an NDR-480 switches off after 3 s"),
        most(&b.id("amps24"), "Highest current of a 24 V supply", amps.value(), "A", 20.0)
            .worst(amps.at)
            .basis("wires.csv of all machines, switched as the program orders. NDR-480-24: 20 A"),
        most(&b.id("phase"), "Highest current of a phase of the mains", phase.value(), "A", 25.0)
            .worst(phase.at)
            .basis("main contactors LC1D25"),
        least(&b.id("vacuum"), "Lowest vacuum while a machine moves with a piece on its cups", held.value(), "kPa", 50.0)
            .worst(held.at)
            .basis("the holding forces of Electrical/vacuum.csv are counted at 50 kPa")
            .note("The leak at the cups is assumed until the first vacuum test"),
        most(&b.id("small_actuators"), "Running time of the busiest small actuator over the fifth that the maker allows", small.value(), "x", 1.0)
            .worst(small.at)
            .basis("mean over some ten minutes, the time in which such a body warms and cools"),
        most(&b.id("shaking"), "Movement between tool and workpiece from the sway of the frame", shaken.value(), "mm", 0.01)
            .worst(shaken.at)
            .basis(format!("forces of all axes against the frame of data/frame_modes.csv with soft joints. Machine on its shelf: {first_hz} Hz, the unlucky end")),
    ];
    out.extend(b.all.iter().filter_map(|r| oven(b, &r.1)).next());
    out
}

/// The board as the control program really heats it.
fn oven(b: &Bench, r: &Value) -> Option<Finding> {
    let o = r["oven"].as_object()?;
    let both = array(&o["solder"]);
    if both.iter().all(|s| f(s, "peak") < 100.0) || b.name == "together" {
        return None;
    }
    let mut bad: Vec<String> = vec![];
    for (s, place) in both.iter().zip(["hottest place", "coldest place"]) {
        // average heating counts the cold wait before the list begins and is judged when the oven runs alone
        let off = array(&s["off"]).iter().map(text).filter(|w| b.name == "alone" || *w != "average heating");
        bad.extend(off.map(|w| format!("{w} at the {place}")));
    }
    if o["cut_out"] == json!(true) {
        bad.push("the cut-out opened".into());
    }
    let moves: Vec<(f64, f64)> =
        array(&o["moves"]).iter().map(|m| (m[0].as_f64().unwrap(), m[1].as_f64().unwrap())).collect();
    let peak = both.iter().map(|s| f(s, "peak")).fold(0.0, f64::max);
    bad.extend(moves.iter().filter(|m| m.1 >= LIQUID).map(|m| format!("moves at {:.0} s with liquid solder", m.0)));
    let last = moves.last().map_or(0.0, |m| m.1);
    if last > HOT {
        bad.push(format!("lets a board of {last:.0} °C go"));
    }
    let q = "What goes wrong with the solder when the control program runs the oven";
    let id = b.id("solder");
    Some(none(&id, q, "figures", &bad, 3).basis(format!(
        "peak {peak:.0} °C, last move at {last:.0} °C, window of the paste in verify/src/physics/recipe.rs"
    )))
}

/// Machines whose own list the program can run.
fn machines(d: &Design) -> Vec<String> {
    let plant = d.json("Control/plant.json");
    let all = plant["machines"].as_object().expect("machines of the plan");
    all.iter().filter(|(_, q)| !array(&q["moves"]["nominal"]).is_empty()).map(|x| x.0.clone()).collect()
}

/// Every machine alone.
pub fn alone(d: &Design) -> Vec<Finding> {
    let names = machines(d);
    let all = side_by_side(&names, workers(), |n| (n.clone(), play(&d.root, &json!({"scene": n, "most": 1800}))));
    judged(d, "alone", "every machine runs its own list by itself, joints of the frame soft", all)
}

/// All machines begin at the same moment.
pub fn together(d: &Design) -> Vec<Finding> {
    let r = play(&d.root, &json!({"scene": "all", "most": TOGETHER_S}));
    judged(d, "together", "all machines begin their lists at the same moment, the first 90 s", vec![("all".into(), r)])
}

/// Every machine alone, with unlucky motors of the factory's own making in all axes.
pub fn made(d: &Design) -> Vec<Finding> {
    let names = machines(d);
    let one = |n: &String| (n.clone(), play(&d.root, &json!({"scene": n, "most": 1800, "motors": "unlucky"})));
    let all = side_by_side(&names, workers(), one);
    judged(d, "made", "every machine runs its own list with the motors of design/Motors, unlucky build", all)
}

/// One product through the line, driven by the factory's own motors.
pub fn made_product(d: &Design) -> Vec<Finding> {
    let r = play(&d.root, &json!({"scene": "product", "motors": "usual"}));
    judged(
        d,
        "madeproduct",
        "one product through the line, all axes with the motors of design/Motors",
        vec![("product".into(), r)],
    )
}

/// One product through the line.
pub fn one_product(d: &Design) -> Vec<Finding> {
    let r = play(&d.root, &json!({"scene": "product"}));
    judged(
        d,
        "oneproduct",
        "one product from the store to the finished device, a simulated person carries and confirms",
        vec![("product".into(), r)],
    )
}

fn judged(d: &Design, name: &str, how: &str, all: Vec<(String, Result<Value, String>)>) -> Vec<Finding> {
    let broken: Vec<String> = all.iter().filter_map(|(n, r)| Some(format!("{n}: {}", r.as_ref().err()?))).collect();
    if !broken.is_empty() {
        broken.iter().for_each(|b| eprintln!("--- {b}\n---"));
        return vec![none(
            &format!("{name}.finished"),
            "Machines that stop or do not reach the end of their list",
            "machines",
            &broken,
            1,
        )];
    }
    let all: Vec<(String, Value)> = all.into_iter().map(|(n, r)| (n, r.unwrap())).collect();
    let mut out = judge(d, &Bench { name, how, all: &all });
    if name.ends_with("product") {
        let r = &all[0].1;
        let watts = f(r, "kWh") * 3.6e6 / f(r, "seconds");
        out[0].note = format!(
            "{:.0} s without the hands, {:.2} kWh, {watts:.0} W on average, {:.0} W at most",
            f(r, "seconds"),
            f(r, "kWh"),
            f(r, "top_W")
        );
    }
    out
}

pub const ALL: [(&str, Model); 5] = [
    ("alone", alone),
    ("together", together),
    ("oneproduct", one_product),
    ("made", made),
    ("madeproduct", made_product),
];

// --- broken parts ---

/// Something breaks while a machine works. Somebody has to notice.
struct Broken {
    what: &'static str,
    scene: Value,
    notices: &'static str,
    drives_see_it: bool, // false: only the judge knows, because it can look at the load
}

fn broken() -> Vec<Broken> {
    let one = |what, scene: Value, notices| Broken { what, scene, notices, drives_see_it: true };
    let hit = |machine: &str, s: f64, what: &str| json!({"scene": machine, "most": 1800, "events": [[s, what]]});
    vec![
        one("an axis of the placing machine is jammed", hit("N08", 3.0, "jam N08/X1"), "finished"),
        one("the turntable of the coil winder is jammed", hit("E-Rotary", 3.0, "jam E-Rotary/R3"), "finished"),
        one("a 48 V supply is nearly dead", hit("N08", 3.0, "supply D1-F3"), "finished"),
        one("no braking resistor behind the lift", hit("N01", 1.0, "resistor D2-S1"), "finished"),
        one("a suction cup is torn", hit("N08", 1.0, "cup N08"), "finished"),
        one("the fan of the oven stands", hit("N09", 5.0, "fan"), "finished"),
        one("the heating element is broken", hit("N09", 5.0, "dead"), "finished"),
        one("the contact of the heater stays closed", hit("N09", 5.0, "relay"), "finished"),
        one("a thermocouple is broken", hit("N09", 60.0, "sensor"), "finished"),
        one("the mains fails while the oven is hot", hit("N09", 200.0, "mains off"), "finished"),
        one("the mains fails while a board hangs on its cups", hit("N14", 20.0, "mains off"), "finished"),
        Broken { drives_see_it: false, ..one("a coupling slips", hit("N08", 1.0, "slip N08/X1"), "place") },
    ]
}

pub struct Noticed {
    pub what: &'static str,
    pub yes: bool,
    pub says: String,
}

/// Breaks one part after the other. The same run without the break must be good, or the test proves nothing.
pub fn spoil(d: &Design) -> Vec<Noticed> {
    let all = broken();
    let mut names: Vec<String> = all.iter().map(|b| text(&b.scene["scene"]).to_string()).collect();
    names.sort();
    names.dedup();
    let fails = |scene: &Value, id: &str| -> (bool, String) {
        let n = text(&scene["scene"]).to_string();
        let got = judged(d, "alone", "", vec![(n, play(&d.root, scene))]);
        let f = got.iter().find(|f| f.id == format!("alone.{id}"));
        f.map_or((true, "no report".into()), |f| (f.status == Status::Fail, f.worst.clone()))
    };
    let good: BTreeMap<String, bool> = side_by_side(&names, workers(), |n| {
        let r = judged(d, "alone", "", vec![(n.clone(), play(&d.root, &json!({"scene": n, "most": 1800})))]);
        (n.clone(), r.iter().all(|f| f.status != Status::Fail))
    })
    .into_iter()
    .collect();
    side_by_side(&all, workers(), |b| {
        let (yes, says) = fails(&b.scene, b.notices);
        let sound = good[text(&b.scene["scene"])];
        let who = if b.drives_see_it { "" } else { ". No drive can see this, the first camera check has to" };
        Noticed {
            what: b.what,
            yes: yes && sound,
            says: if sound { format!("{says}{who}") } else { "fails without the break too".into() },
        }
    })
}
