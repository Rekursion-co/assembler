//! Engineering models: a textbook formula, a standard or a data sheet, applied to the tables of the design.
//!
//! No model uses code from design/src. If it did, it would repeat the mistakes of the programs that made the tables.

use crate::judge::Finding;
use crate::physics;
use crate::table::Design;

pub mod beams;
pub mod calibrator;
pub mod chatter;
pub mod cost;
pub mod distance;
pub mod electrical;
pub mod extractor;
pub mod fast;
pub mod finisher;
pub mod first_line;
pub mod fitting;
pub mod force_button;
pub mod gauging;
pub mod gearboxes;
pub mod gerber;
pub mod hatches;
pub mod heat;
pub mod laserbox;
pub mod lifting;
pub mod light_gate;
pub mod linear;
pub mod load_cells;
pub mod longbed;
pub mod longmill;
pub mod maker;
pub mod making;
pub mod metal_switch;
pub mod millcell;
pub mod milling;
pub mod motion;
pub mod motorcell;
pub mod motormaking;
pub mod nest_bench;
pub mod pallet;
pub mod panel;
pub mod panel_stand;
pub mod process;
pub mod rail_board;
pub mod rail_room;
pub mod safety;
mod sensor_board;
pub mod sensor_maker;
mod step_board;
mod step_drive;
mod step_stand;
pub mod structure;
pub mod tolerance;
pub mod turning;
pub mod two_coils;
pub mod vision;

pub type Model = fn(&Design) -> Vec<Finding>;

/// In the order of models/results.csv.
pub const ALL: [(&str, Model); 43] = [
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
    ("first_line", first_line::run),
    ("finisher", finisher::run),
    ("sensor_maker", sensor_maker::run),
    ("rail_board", rail_board::run),
    ("rail_room", rail_room::run),
    ("step_board", step_board::run),
    ("step_drive", step_drive::run),
    ("distance", distance::run),
    ("distance_light", distance::light),
    ("light_gate", light_gate::run),
    ("metal_switch", metal_switch::run),
    ("force_button", force_button::run),
    ("calibrator", calibrator::run),
    ("physics", physics::single::run),
    ("maker", maker::run),
    ("motorcell", motorcell::run),
    ("motormaking", motormaking::run),
    ("laserbox", laserbox::run),
    ("longmill", longmill::run),
    ("long_chatter", longmill::depths),
    ("long_milling", longmill::work),
    ("millcell", millcell::run),
    ("chatter", chatter::run),
    ("milling", milling::run),
    ("extractor", extractor::run),
    ("fast", fast::run),
    ("linear", linear::run),
    ("turning", turning::run),
    ("gauging", gauging::run),
    ("lifting", lifting::run),
    ("fitting", fitting::run),
    ("gearboxes", gearboxes::run),
    ("load_cells", load_cells::run),
];

/// Runs the models of some areas, or all if none is named, side by side.
pub fn run(d: &Design, areas: &[String]) -> Vec<Finding> {
    let wanted = |a: &str| areas.is_empty() || areas.iter().any(|x| x == a);
    std::thread::scope(|s| {
        let running: Vec<_> = ALL.iter().filter(|(a, _)| wanted(a)).map(|(_, f)| s.spawn(move || f(d))).collect();
        running.into_iter().flat_map(|t| t.join().expect("a model stopped")).collect()
    })
}

/// Name of the model that gives a result. motion.gearhead_speed is worked out with the tolerances, the room for the rail boards in a model of its own.
pub fn area_name(id: &str) -> &str {
    match id {
        "motion.gearhead_speed" => "tolerance",
        "rail_board.room" => "rail_room",
        _ => id.split('.').next().unwrap(),
    }
}

/// The model that gives a result.
pub fn area_of(id: &str) -> Model {
    let area = area_name(id);
    ALL.iter().find(|(a, _)| *a == area).unwrap_or_else(|| panic!("no model for {id}")).1
}
