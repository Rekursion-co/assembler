//! Engineering models: a textbook formula, a standard or a data sheet, applied to the tables of the design.
//!
//! No model uses code from design/src. If it did, it would repeat the mistakes of the programs that made the tables.

use crate::judge::Finding;
use crate::physics;
use crate::table::Design;

pub mod beams;
pub mod chatter;
pub mod cost;
pub mod electrical;
pub mod extractor;
pub mod fast;
pub mod heat;
pub mod maker;
pub mod making;
pub mod millcell;
pub mod milling;
pub mod motion;
pub mod motorcell;
pub mod motormaking;
pub mod process;
pub mod safety;
pub mod structure;
pub mod tolerance;
pub mod vision;

pub type Model = fn(&Design) -> Vec<Finding>;

/// In the order of models/results.csv.
pub const ALL: [(&str, Model); 19] = [
    ("motion", motion::run),
    ("structure", structure::run),
    ("heat", heat::run),
    ("electrical", electrical::run),
    ("safety", safety::run),
    ("tolerance", tolerance::run),
    ("making", making::run),
    ("process", process::run),
    ("vision", vision::run),
    ("cost", cost::run),
    ("physics", physics::single::run),
    ("maker", maker::run),
    ("motorcell", motorcell::run),
    ("motormaking", motormaking::run),
    ("millcell", millcell::run),
    ("chatter", chatter::run),
    ("milling", milling::run),
    ("extractor", extractor::run),
    ("fast", fast::run),
];

/// Runs the models of some areas, or all if none is named, side by side.
pub fn run(d: &Design, areas: &[String]) -> Vec<Finding> {
    let wanted = |a: &str| areas.is_empty() || areas.iter().any(|x| x == a);
    std::thread::scope(|s| {
        let running: Vec<_> = ALL.iter().filter(|(a, _)| wanted(a)).map(|(_, f)| s.spawn(move || f(d))).collect();
        running.into_iter().flat_map(|t| t.join().expect("a model stopped")).collect()
    })
}

/// The model that gives a result. motion.gearhead_speed is worked out with the tolerances, the cables with the prices.
pub fn area_of(id: &str) -> Model {
    let area = match id {
        "motion.gearhead_speed" => "tolerance",
        _ => id.split('.').next().unwrap(),
    };
    ALL.iter().find(|(a, _)| *a == area).unwrap_or_else(|| panic!("no model for {id}")).1
}
