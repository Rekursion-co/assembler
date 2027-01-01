//! Plants faults in the tables of the design and proves that the models notice them. A check that never fails proves nothing.

use std::collections::BTreeMap;
use std::sync::{Arc, Mutex};

use serde_json::{Value, json};

use crate::geometry;
use crate::judge::{Finding, Status, g};
use crate::models;
use crate::table::{Bend, Change, Design, Edit, Row, axis, num, re};

pub struct Fault {
    pub name: &'static str,
    pub table: &'static str,
    pub change: Edit,
    pub notices: &'static str, // the result that has to fail
}

/// Changes every row.
pub(crate) fn every(change: impl Fn(&mut Row) + Send + Sync + 'static) -> Change {
    Arc::new(move |t| t.iter_mut().for_each(&change))
}

/// Changes the first row that fits.
pub(crate) fn first(
    fits: impl Fn(&Row) -> bool + Send + Sync + 'static,
    change: impl Fn(&mut Row) + Send + Sync + 'static,
) -> Change {
    Arc::new(move |t| change(t.iter_mut().find(|r| fits(r)).expect("no row fits, the fault cannot be planted")))
}

/// A change that touches only the rows that fit.
pub(crate) fn on(fits: impl Fn(&Row) -> bool, change: impl Fn(&mut Row)) -> impl Fn(&mut Row) {
    move |r| {
        if fits(r) {
            change(r);
        }
    }
}

/// Keeps only the rows that fit.
pub(crate) fn keep(fits: impl Fn(&Row) -> bool + Send + Sync + 'static) -> Change {
    Arc::new(move |t| {
        let n = t.len();
        t.retain(&fits);
        assert!(t.len() < n, "no row was lost, the fault cannot be planted");
    })
}

pub(crate) fn times(column: &'static str, k: f64) -> impl Fn(&mut Row) {
    move |r| r.set(column, r.f(column) * k)
}

pub(crate) fn more(column: &'static str, by: f64) -> impl Fn(&mut Row) {
    move |r| r.set(column, r.f(column) + by)
}

pub(crate) fn set(column: &'static str, value: &'static str) -> impl Fn(&mut Row) {
    move |r| r.set(column, value)
}

fn swap(column: &'static str, old: &'static str, new: &'static str) -> impl Fn(&mut Row) {
    move |r| r.set(column, r[column].replace(old, new))
}

pub(crate) fn is(column: &'static str, value: &'static str) -> impl Fn(&Row) -> bool {
    move |r| &r[column] == value
}

/// Moves a whole cable loop of a cell, both clamps at once.
fn shifted(by: [f64; 3]) -> impl Fn(&mut Row) {
    move |r| {
        for clamp in ["clamp_moving", "clamp_still"] {
            let at: Vec<String> =
                r[clamp].split_whitespace().enumerate().map(|(i, v)| (num(v) + by[i % 3]).to_string()).collect();
            r.set(clamp, at.join(" "));
        }
    }
}

pub(crate) fn any(_: &Row) -> bool {
    true
}

pub fn list() -> Vec<Fault> {
    let mut all = vec![];
    let mut plant = |name, table, change, notices| {
        all.push(Fault { name, table, change: Edit::Rows(change), notices });
    };

    plant("all loads eight times heavier", "data/axes.csv", every(times("moved_kg", 8.0)), "motion.screw_torque");
    plant("screws turn four times faster", "data/axes.csv", every(times("motor_rpm", 4.0)), "motion.screw_dn");
    let heavy = |r: &Row| &r["dir"] == "z" && &r["brake"] == "brake" && r.f("moved_kg") > 2.0;
    plant(
        "brake left off one vertical axis",
        "data/axes.csv",
        first(heavy, set("brake", "none")),
        "motion.vertical_brake",
    );
    plant("weaker brakes", "Electrical/stopping.csv", every(times("motor_brake_Nm", 0.5)), "motion.brake_margin");
    plant(
        "screws hand-tight only",
        "Machines/N07/joints.csv",
        every(times("clamp_N", 0.01)),
        "structure.joint_friction",
    );
    plant("bracket bends", "Stages/adapters.csv", first(any, set("bend_mm", "0.4")), "structure.bracket_bend");
    plant(
        "cabinet with five times the motors",
        "Electrical/drives.csv",
        every(times("watts", 5.0)),
        "heat.cabinet_rise",
    );
    plant(
        "bed twice as long",
        "Machines/N18/parts.csv",
        first(is("name", "Sole plate"), set("size", "4300x200x12")),
        "heat.bed_growth",
    );
    let oven =
        |value: &'static str| move |r: &Row| &r["machine"] == "N09" && &r["do"] == "heat" && &r["value"] == value;
    plant(
        "oven set to the temperature of the paste, not of the air",
        "inputs/recipes.csv",
        first(oven("257"), set("value", "240")),
        "heat.solder_curve",
    );
    plant(
        "soldering at 270 °C",
        "inputs/recipes.csv",
        first(oven("257"), |r| {
            r.set("value", "270");
            r.set("hold_s", "90");
        }),
        "heat.solder_curve",
    );
    plant(
        "oven heats up slowly",
        "inputs/recipes.csv",
        first(oven("210"), set("rate_K_s", "0.3")),
        "heat.solder_curve",
    );
    plant(
        "oven with the old heater and limit",
        "Electrical/heaters.csv",
        first(is("machine", "N09"), |r| {
            r.set("watts", "600");
            r.set("limit_C", "280");
        }),
        "heat.solder_curve",
    );
    plant(
        "both heat limits on one contactor",
        "Electrical/heaters.csv",
        every(|r| {
            let same = r["first_opens"].to_string();
            r.set("second_opens", same);
        }),
        "heat.cutout_current",
    );

    plant(
        "coils of the oven half as long",
        "inputs/buy_as.csv",
        first(|r| r["match"].contains("Kanthal"), set("specification", "1.05 m for each coil")),
        "heat.element",
    );
    plant(
        "only the limit relays have thermocouples",
        "Electrical/terminals_to_buy.csv",
        first(|r| r["item"].starts_with("Thermocouple"), set("quantity", "3")),
        "electrical.thermocouples",
    );
    plant(
        "thermocouples through a copper cable",
        "Machines/N09/wires.csv",
        first(is("device", "Oven heater"), set("cores", "8")),
        "electrical.thermocouples",
    );
    plant(
        "oven wire too thin",
        "Machines/N09/wires.csv",
        every(|r| {
            if !r["area_mm2"].is_empty() {
                r.set("area_mm2", "0.25");
            }
        }),
        "electrical.wire_load",
    );
    plant("long thin supply wire", "Machines/N09/wires.csv", every(set("drop_pct", "7")), "electrical.voltage_drop");
    plant(
        "fuse too big for its cable",
        "Electrical/feeds.csv",
        first(is("cable_mm2", "0.75"), set("protection_A", "10")),
        "electrical.rail_fuses",
    );
    plant(
        "supply without a breaker",
        "Electrical/circuits.csv",
        first(any, set("breaker", "")),
        "electrical.supply_breakers",
    );
    plant(
        "feed cables five times as long",
        "Electrical/feeds.csv",
        every(times("length_m", 5.0)),
        "electrical.total_drop",
    );
    plant(
        "all supplies on one phase",
        "Electrical/circuits.csv",
        every(set("phase", "L1")),
        "electrical.contactor_load",
    );
    plant(
        "one residual current device for all",
        "Electrical/circuits.csv",
        every(set("residual_device", "R1")),
        "electrical.leakage_sum",
    );
    plant(
        "a kind of cable is forgotten",
        "Electrical/terminals_to_buy.csv",
        first(|r| r["item"].starts_with("signal cable"), set("item", "")),
        "cost.cables_counted",
    );
    plant(
        "part watched by a camera check that does not exist",
        "inputs/watches.csv",
        first(|r| &r["machine"] == "N07" && &r["duty"] == "capture", set("signal", "-1vision: grip")),
        "electrical.watches_placed",
    );
    plant(
        "part sensor 30 mm beside its place",
        "inputs/watches.csv",
        first(is("decision", "on the machine"), more("y", 30.0)),
        "electrical.watches_placed",
    );
    plant("all sensors on one line", "Control/address.csv", every(set("line", "1")), "electrical.bus_scan");
    plant(
        "two drives in one place",
        "Electrical/Cabinets/layout.csv",
        Arc::new(|t| {
            let (x, y) = (t[1]["x"].to_string(), t[1]["y"].to_string());
            t[0].set("x", x);
            t[0].set("y", y);
        }),
        "electrical.cabinet_layout",
    );
    plant(
        "wire in the cabinet with an open end",
        "Electrical/Cabinets/connections.csv",
        first(any, set("to_device", "")),
        "electrical.cabinet_layout",
    );
    plant(
        "a machine without its earth wire",
        "Electrical/Cabinets/earth.csv",
        first(is("part", "machine N09"), set("part", "")),
        "electrical.cabinet_layout",
    );
    plant(
        "cabinet gets hot",
        "Electrical/Cabinets/heat.csv",
        every(times("inside_C_with_fans", 1.4)),
        "electrical.cabinet_layout",
    );
    plant(
        "second brake of N01 on the feed that a stop leaves on",
        "Machines/N01/cores.csv",
        first(is("device_terminal", "24S+"), set("device_terminal", "24L+")),
        "electrical.stop_feed",
    );
    plant(
        "1 A fuse for the 1.3 A of that brake",
        "Electrical/feeds.csv",
        first(is("feed", "N01 switched"), set("protection_A", "1.0")),
        "electrical.stop_feed",
    );
    plant(
        "lever switch on the winding arm",
        "Electrical/home_switches.csv",
        first(is("axis", "E-Winder/R7"), set("mount", "micro switch SS-5GL")),
        "electrical.home_switch_speed",
    );
    plant(
        "motor on a flat cable",
        "data/cable_loops.csv",
        first(|r| r["what"].starts_with("X linear motor motor"), set("shape", "U loop, flat cable")),
        "electrical.cable_room",
    );

    plant(
        "saw blade turns half as fast",
        "Machines/H-Stock-saw/moves.csv",
        every(|r| {
            if r["axis"].ends_with("/R6") {
                r.set("target", r.f("target") * 0.5);
            }
        }),
        "process.saw_feed",
    );
    plant(
        "small motor without an order",
        "Control/actions.csv",
        every(|r| {
            if r["output"].starts_with("N08/F6") {
                r.set("action", "");
            }
        }),
        "process.axes_commanded",
    );
    plant(
        "all prices go up by two fifths",
        "data/cost_lines.csv",
        every(|r| {
            times("mid_USD", 1.4)(r);
            times("each_USD", 1.4)(r);
        }),
        "cost.parts_total",
    );
    plant(
        "a mill cell that got dearer after the plan",
        "Mill/inputs/more.csv",
        every(times("usd", 1.5)),
        "cost.plan_table",
    );
    plant(
        "a cut list that buys boxes as solid blocks",
        "Mill/build/cut_list.csv",
        every(times("buy_kg", 2.5)),
        "cost.plan_table",
    );
    plant(
        "a shop that asks for twice the hours for a spindle",
        "inputs/cell_outside.csv",
        every(times("hours", 2.0)),
        "cost.plan_table",
    );
    let first_line = "../planning/first_line.csv";
    plant(
        "who takes over a job waits too",
        first_line,
        first(is("place", "C-Passive-scanner"), set("state", "waits")),
        "first_line.table",
    );
    plant(
        "a step drive of a cell that is taken away twice",
        "Electrical/Cells/replaces.csv",
        first(is("item", "CL57E-4A"), set("pieces", "7")),
        "cost.cell_lumps",
    );
    plant(
        "a load cell between two plates without a seat",
        "Units/feeds.csv",
        keep(|r| !r["name"].contains("cell_seat")),
        "load_cells.path",
    );
    plant(
        "a load cell of 44 N in a press of 350 N",
        "Parts/choice.csv",
        first(is("part_number", "FX293X-100A-0200-L"), set("part_number", "FX293X-040B-0010-L")),
        "load_cells.range",
    );
    plant(
        "a limit just above the signal of an empty nest",
        "inputs/watches.csv",
        first(is("limit", "1000 to 5000"), set("limit", "600 to 5000")),
        "load_cells.signal",
    );
    plant(
        "a load cell more that nobody reads",
        "../planning/swaps.csv",
        first(is("name", "DYHW-108-H3.5-20kg"), set("pieces", "1")),
        "load_cells.unread",
    );
    plant(
        "a sensor that nobody has decided to make or to buy",
        "../planning/first_sensors.csv",
        keep(|r| &r["place"] != "N02"),
        "first_line.table",
    );
    plant(
        "a machine of the first product waits",
        first_line,
        first(is("place", "N16"), set("state", "waits")),
        "first_line.needed",
    );
    plant(
        "machines with twice the bought parts of the order list",
        "Parts/choice.csv",
        every(times("quantity", 2.0)),
        "first_line.adds_up",
    );
    plant(
        "a gauge cell too short for the plates of the edge finisher",
        "Gauge/inputs/process.csv",
        first(is("name", "long_mm"), times("value", 0.45)),
        "first_line.reach",
    );
    plant(
        "eight docks wait and all machines come back",
        first_line,
        every(|r| {
            if &r["place"] != "N02-D" {
                r.set("state", "works");
            }
        }),
        "first_line.docks",
    );
    let swaps = "../planning/swaps.csv";
    plant(
        "a swap that costs more than the part it replaces",
        swaps,
        first(is("name", "CS-5MB"), set("new_USD", "30")),
        "cost.swaps",
    );
    plant(
        "one supply too many left out",
        swaps,
        first(is("name", "NDR-480-48"), set("pieces", "4")),
        "first_line.supplies",
    );
    plant(
        "sea freight at twice the weight, booked as before",
        "../planning/freight.csv",
        first(is("route", "China"), |r| {
            r.set("amount", "1380");
            r.set("USD", "2747");
        }),
        "first_line.freight",
    );
    plant(
        "a cell left out of the price plan",
        "../planning/price_plan.csv",
        keep(|r| !r["what"].starts_with("Motor cell")),
        "cost.plan_table",
    );

    plant(
        "board finisher with poor cameras",
        "Modules/N21/accuracy.csv",
        every(times("value", 2.0)),
        "finisher.placement",
    );
    plant(
        "small nozzle for a heavy part",
        "Modules/N21/nozzles.csv",
        first(is("nozzle", "505"), set("heaviest_g", "25")),
        "finisher.nozzle_hold",
    );
    plant("Z motor of a third of the size", "Modules/N21/axes.csv", every(times("holding_Nm", 0.3)), "finisher.torque");
    plant(
        "thin plate behind the beam",
        "Modules/N21/boxes.csv",
        first(is("part", "back"), more("z1", -50.0)),
        "finisher.probe_sag",
    );
    plant(
        "nozzle rack 40 mm higher",
        "Modules/N21/boxes.csv",
        first(is("part", "nozzle_rack"), more("z1", 40.0)),
        "finisher.travel",
    );
    plant(
        "a family of bought parts left out",
        "../planning/sourced.csv",
        keep(|r| &r["family"] != "switches"),
        "cost.sourced",
    );
    plant(
        "somebody types in the weight of the brackets",
        "data/cost_lines.csv",
        first(|r| r["what"].starts_with("brackets and made parts"), set("quantity", "140")),
        "cost.stage_metal",
    );
    plant(
        "a bracket gets four times the metal",
        "Parts/cut_list.csv",
        first(|r| r["for"].starts_with("bracket ") && r.f("kg") > 1.0, times("kg", 4.0)),
        "cost.stage_metal",
    );
    plant(
        "a place that waits still pays for its brackets",
        "Parts/stage_metal.csv",
        keep(|r| &r["place"] != "S-Dry-exchange"),
        "cost.plan_table",
    );
    plant(
        "a price changed after the review",
        "data/cost_lines.csv",
        first(|r| r["name"].starts_with("CL57E"), times("mid_USD", 1.2)),
        "cost.sourced",
    );
    plant(
        "every kind of board needs a hand",
        "../planning/projects.csv",
        every(|r| {
            if &r["program"] == "yes" {
                r.set("left_for_hands", "a pin");
            }
        }),
        "finisher.projects",
    );
    plant("cables twice as thick", "Modules/N21/chain.csv", every(times("diameter_mm", 1.3)), "finisher.chain_fill");
    plant(
        "a rail box moved into its machine",
        "../electronics/R1/room.csv",
        first(is("rail", "N18"), more("y", 150.0)),
        "rail_board.room",
    );
    plant(
        "one board more on a rail than its box holds",
        "../electronics/R1/room.csv",
        first(is("boards", "3"), set("box", "170x130x60")),
        "rail_board.room",
    );
    plant(
        "a hole forgotten in a table",
        "Modules/N21/holes.csv",
        keep(|r| !(&r["part"] == "x_tray" && r.f("x") > 80.0 && r.f("x") < 100.0)),
        "finisher.holes",
    );
    plant(
        "ramp of a home flag too low",
        "Modules/N21/home.csv",
        first(any, set("ramp_high", "5")),
        "finisher.home_switch",
    );
    plant(
        "screw of N21 at the edge of the plate",
        "Modules/N21/joints.csv",
        first(is("into", "N18 sole plate"), |r| {
            let p = r["places"].replace("128 -276", "128 -290");
            r.set("places", p);
        }),
        "finisher.plate_edge",
    );
    const CARD: &str = "../electronics/panel_card.csv";
    let panel = "finisher.panels";
    plant("two wires of the panel card swapped", CARD, first(is("to", "26"), set("to", "27")), panel);
    plant(
        "another resistor beside the kind of the panel",
        CARD,
        first(is("to", "19"), set("through", "22 kOhm 1 %")),
        panel,
    );
    plant(
        "one piece of a panel is loaded with the program of another kind",
        "../electronics/F1/cap.csv",
        first(is("program", "f1_890.bin"), set("program", "f1_44.bin")),
        panel,
    );
    plant("a gate that nobody tests", "../electronics/G1/tests.csv", keep(|r| !r["what"].ends_with("@13")), panel);
    plant(
        "limits that forget what the input of the stand takes",
        "../electronics/T1/tests_1.csv",
        first(is("what", "3"), set("low", "2.45")),
        panel,
    );
    plant(
        "the test program stays in a switch",
        "../electronics/I1/tests.csv",
        keep(|r| &r["what"] != "i1.bin@4"),
        panel,
    );
    plant(
        "new thread beside an old one",
        "Modules/N21/n18_holes.csv",
        first(any, set("metal_to_next_mm", "2")),
        "finisher.plate_holes",
    );
    plant(
        "weak beams under the line",
        "Frame/light.csv",
        every(|r| {
            if &r["name"] == "Deck beam" {
                r.set("safety", "2.1");
            }
        }),
        "finisher.deck_beam",
    );
    plant(
        "half of the probe wires forgotten in one chain",
        "Modules/N21/chain.csv",
        first(|r| &r["chain"] == "Y" && r["what"].starts_with("probe"), set("pieces", "32")),
        "finisher.probes",
    );
    plant(
        "short screws in the walls",
        "Modules/N21/joints.csv",
        first(is("into", "wall_west"), times("in_thread_mm", 0.5)),
        "finisher.threads",
    );

    plant(
        "two wires of N21 changed over",
        "Modules/N21/wires.csv",
        first(is("net", "S2A"), set("net", "S2B")),
        "finisher.wiring",
    );
    plant(
        "motors of N21 on each other's plugs",
        "Modules/N21/wires.csv",
        every(|r| {
            let to = match &r["socket"] {
                "X7" => "X8",
                "X8" => "X7",
                _ => return,
            };
            r.set("socket", to);
        }),
        "finisher.drive_wires",
    );
    plant("brake of Z of N21 forgotten", "Modules/N21/wires.csv", keep(|r| &r["net"] != "BR3"), "finisher.drive_wires");
    plant(
        "settings of the rail board of N21 for another output",
        "Modules/N21/setup.csv",
        first(any, |r| r.set("words", r["words"].replace(" 2200 ", " 2300 "))),
        "finisher.wiring",
    );
    plant(
        "a pump of twice the current",
        "Modules/N21/wires.csv",
        every(|r| {
            if &r["job"] == "pump" {
                r.set("amps", "2.4");
            }
        }),
        "finisher.currents",
    );
    plant(
        "rail boards for ten factories",
        "../electronics/R1/boards.csv",
        Arc::new(|t| *t = t.iter().cycle().take(10 * t.len()).cloned().collect()),
        "finisher.hours",
    );
    plant(
        "a limit that the tester cannot reach",
        "../electronics/R1/tests_MV.csv",
        first(is("kind", "volts"), set("high", "6.6")),
        "finisher.limits",
    );

    plant(
        "cheap scale of 10 um",
        "Modules/N22/accuracy.csv",
        first(|r| r["name"].starts_with("grating"), set("value", "10")),
        "sensor_maker.distance_reference",
    );
    plant(
        "load cell of a tenth of the class",
        "Modules/N22/accuracy.csv",
        first(|r| r["name"].starts_with("cell of 981"), times("value", 5.0)),
        "sensor_maker.force_reference",
    );
    plant(
        "press without its gearbox",
        "Modules/N22/axes.csv",
        first(is("axis", "press"), set("gear", "1")),
        "sensor_maker.torque",
    );
    plant(
        "thin wire for the lever spring",
        "Modules/N22/purchased.csv",
        every(swap("name", "wire 1.4", "wire 1.2")),
        "sensor_maker.hold",
    );
    plant(
        "spring of a few turns",
        "Modules/N22/purchased.csv",
        every(swap("name", "13 turns", "7 turns")),
        "sensor_maker.spring",
    );
    plant(
        "crosshead of 6 mm",
        "Modules/N22/boxes.csv",
        first(is("part", "cross_low"), more("z1", -8.0)),
        "sensor_maker.press",
    );
    plant(
        "deck of 5 mm",
        "Modules/N22/boxes.csv",
        first(is("part", "deck"), more("z0", 7.5)),
        "sensor_maker.press_gives",
    );
    plant(
        "large sensor below the small cell",
        "Modules/N22/recipes.csv",
        first(is("sensor", "F1 222 N"), set("tip", "force_50")),
        "sensor_maker.overload",
    );
    plant(
        "target 100 mm farther away",
        "Modules/N22/geometry.csv",
        first(is("name", "white_y"), more("value", -100.0)),
        "sensor_maker.places",
    );
    plant(
        "button of another height",
        "Modules/N22/recipes.csv",
        first(is("sensor", "F1 890 N"), more("high_mm", 0.4)),
        "sensor_maker.nests",
    );
    plant(
        "home switch 1 mm closer",
        "Modules/N22/home.csv",
        first(any, more("pushed_from_back", -1.0)),
        "sensor_maker.home_switch",
    );
    plant(
        "wires of a load cell changed over",
        "Modules/N22/wires.csv",
        first(is("net", "S1P"), set("net", "S1N")),
        "sensor_maker.wiring",
    );
    plant("sensors for ten lines", "Modules/N22/recipes.csv", every(times("pieces", 10.0)), "sensor_maker.hours");
    plant(
        "steel target known to a tenth of a millimetre",
        "Modules/N22/accuracy.csv",
        first(|r| r["name"].starts_with("height of the target"), set("value", "100")),
        "sensor_maker.metal_reference",
    );
    plant(
        "24 V for a button that stands 5 V",
        "Modules/N22/recipes.csv",
        first(is("sensor", "F1 222 N"), set("supply_V", "24")),
        "sensor_maker.nests",
    );
    plant(
        "lamp above glued on 4 mm beside its place",
        "Modules/N22/places.csv",
        first(is("place", "lamp above"), more("x", 4.0)),
        "sensor_maker.light",
    );
    plant(
        "short screws in the press",
        "Modules/N22/joints.csv",
        first(is("into", "column_west"), times("in_thread_mm", 0.3)),
        "sensor_maker.threads",
    );
    plant(
        "a hole of N22 forgotten",
        "Modules/N22/holes.csv",
        Arc::new(|t: &mut Vec<Row>| {
            let i = t.iter().position(|r| &r["part"] == "sled").expect("a hole in the sled");
            t.remove(i);
        }),
        "sensor_maker.holes",
    );
    plant(
        "a motor for the price of the whole module",
        "Modules/N22/price.csv",
        first(is("name", "EG17-G5"), set("USD", "600")),
        "sensor_maker.price",
    );

    plant(
        "a hundred times the load on the axes",
        "data/axes.csv",
        every(times("moved_kg", 100.0)),
        "step_drive.faults",
    );
    plant(
        "the loose gearbox on the print head",
        "Parts/mechanics.csv",
        first(|r| &r["axis"] == "H-Polymer/X1" && &r["role"] == "gearbox", set("part_number", "MGL17-G5")),
        "gearboxes.play",
    );
    plant(
        "gearboxes with four times the play",
        "inputs/gearboxes.csv",
        every(times("play_arcmin", 4.0)),
        "gearboxes.play",
    );
    plant(
        "a printer lift with three times the weight and force",
        "data/axes.csv",
        first(is("axis", "N16/Z6"), |r: &mut Row| {
            times("moved_kg", 3.0)(r);
            times("force_N", 3.0)(r);
        }),
        "gearboxes.load",
    );
    plant(
        "the old rack, 1 mm higher, on the seat of the new one",
        "inputs/racks.csv",
        every(set("pitch_line_mm", "20.9")),
        "gearboxes.mesh",
    );
    plant(
        "threads for a rack with other holes",
        "inputs/racks.csv",
        every(set("hole_pitch_mm", "180")),
        "gearboxes.rack",
    );
    plant(
        "a gearbox for a short shaft",
        "inputs/gearboxes.csv",
        first(is("name", "MGL17-G5"), set("shaft_to_mm", "10.5")),
        "gearboxes.fit",
    );
    plant(
        "brakes that hold nearly nothing",
        "../physics/motors.csv",
        every(times("brake_Nm", 0.02)),
        "step_drive.stop_drop",
    );
    plant(
        "a hundred times the load when a hanging axis is switched on",
        "data/axes.csv",
        every(times("moved_kg", 100.0)),
        "step_drive.start_drop",
    );
    for (name, row, value, check) in [
        ("brake of a hanging axis opens without a proof of the encoder", "proof", "0", "step_drive.blind_start"),
        ("proof of the encoder without its last six pushes", "sure", "0", "step_drive.chance"),
        ("rotor may run away from the field while its brake opens", "astray", "9", "step_drive.backwards"),
        ("step drive that learns its load while a belt still hums", "calm", "0", "step_drive.belt_lag"),
        ("step drive that hums and does not get softer", "hum", "9", "step_drive.belt_hum"),
        ("step drive that brakes with all its might at any supply voltage", "soft", "999", "step_drive.bus_four"),
        ("step drive with 5 A for the press", "most", "5", "step_drive.press"),
        ("step drive that lets 9 A pass", "most", "9", "step_board.burst_shunt"),
    ] {
        plant(name, "../electronics/D4/guards.csv", first(is("name", row), set("value", value)), check);
    }
    plant("motors of the step drives draw 5 A more", "data/axes.csv", every(more("run_A", 5.0)), "step_board.board_C");
    plant(
        "measuring resistors of D4 not in its parts list",
        "../electronics/D4/parts.csv",
        keep(|r| &r["kind"] != "SHUNT"),
        "step_board.parts",
    );
    plant(
        "gate of a transistor of D4 without its wire",
        "../electronics/D4/made/netlist.csv",
        keep(|r| &r["net"] != "GH1AP" || !r["part"].starts_with('R')),
        "step_board.single_pads",
    );
    plant(
        "copper of D4 that joins 12 V with 5 V",
        "../electronics/D4/made/netlist.csv",
        first(is("net", "12V"), set("net", "5V")),
        "step_board.copper_files",
    );
    plant(
        "D4 four times as dear",
        "../electronics/D4/parts.csv",
        every(times("unit_USD", 4.0)),
        "step_board.price_there",
    );
    plant(
        "savings of D4 not brought up to date",
        "../electronics/D4/savings.csv",
        first(is("name", "board.each_USD"), times("value", 0.9)),
        "step_board.savings_right",
    );
    plant(
        "sockets of D4 that melt in the oven",
        "../electronics/D4/parts.csv",
        first(is("kind", "PLUG"), set("oven_C", "220")),
        "step_board.oven_low",
    );
    plant(
        "wrong resistor on the load card of D4",
        "../electronics/D4/load_card.csv",
        first(is("through", "33 kOhm 1 %"), set("through", "10 kOhm 1 %")),
        "step_board.stand_sound",
    );
    plant(
        "test of D4 that takes any voltage",
        "../electronics/D4/tests.csv",
        first(
            |r| (&r["kind"], &r["what"]) == ("volts", "7"),
            |r| {
                r.set("low", "0");
                r.set("high", "4.5");
            },
        ),
        "step_board.stand_blind",
    );

    plant("hazard without a measure", "Papers/hazards.csv", first(any, set("measure", "")), "safety.hazard_measures");
    plant(
        "remaining risk of a hazard not filled in",
        "Papers/hazards.csv",
        first(any, set("risk_left", "")),
        "safety.hazard_measures",
    );
    plant(
        "evidence of a hazard does not exist",
        "Papers/hazards.csv",
        first(any, set("evidence", "Papers/none.csv")),
        "safety.hazard_measures",
    );
    plant(
        "wire of an emergency stop button missing",
        "Electrical/Safety/wiring.csv",
        first(
            |r| [&r["from_device"], &r["to_device"]].contains(&"S4"),
            |r| {
                r.set("from_terminal", "");
                r.set("to_terminal", "");
            },
        ),
        "safety.function_wiring",
    );
    plant(
        "locks open after two seconds",
        "Electrical/Safety/logic.csv",
        first(is("name", "STILL"), set("value", "2")),
        "safety.function_wiring",
    );
    plant(
        "door lock without its constant supply",
        "Electrical/Safety/wiring.csv",
        keep(|r| (&r["to_device"], &r["to_terminal"]) != ("B2", "R+")),
        "safety.function_wiring",
    );
    plant(
        "thin cable to a door lock, two cores short",
        "Electrical/Safety/cables.csv",
        first(is("cable", "WB2"), set("take", "control cable 4 x 0.22 mm2")),
        "safety.function_wiring",
    );
    plant(
        "one fault of the safety circuit is dangerous",
        "Electrical/Safety/faults.csv",
        first(any, set("dangerous", "1: power stays on")),
        "safety.function_wiring",
    );
    plant(
        "door lock without an escape release",
        "Parts/to_order.csv",
        first(|r| r["item"].contains("guard lock"), set("item", "Door switches with guard lock")),
        "safety.parts_bought",
    );
    plant(
        "gloves for the blades not bought",
        "data/cost_lines.csv",
        keep(|r| !r.cells().iter().any(|c| c.contains("Cut-resistant"))),
        "safety.parts_bought",
    );
    plant(
        "bench trial without a safety text",
        "Papers/trials.csv",
        first(any, set("before_you_start", "")),
        "safety.trials_safe",
    );
    plant(
        "process trial that does not say who may do it",
        "../planning/trials.csv",
        first(is("id", "P04"), set("who", "")),
        "safety.trials_safe",
    );
    plant(
        "hood three times as far from the work",
        "inputs/fumes.csv",
        every(|r| {
            if !r["distance_m"].is_empty() {
                r.set("distance_m", r.f("distance_m") * 3.0);
            }
        }),
        "safety.fume_air",
    );
    plant("hood catches only half", "inputs/fumes.csv", every(times("caught", 0.5)), "safety.fumes");
    plant(
        "safety function fails more often",
        "Electrical/safety.csv",
        every(times("failures_per_hour", 20.0)),
        "safety.function_level",
    );
    plant("axis that stops slowly", "Electrical/stopping.csv", every(times("stop_s", 40.0)), "safety.door_lock_time");

    plant(
        "drawing that does not agree",
        "data/drawcheck.csv",
        first(any, set("result", "hole missing")),
        "making.drawings_agree",
    );
    plant(
        "wrong tapping drill",
        "Frame/holes.csv",
        first(is("kind", "tapped"), times("dia", 1.2)),
        "making.thread_drills",
    );
    plant(
        "frame part that is not in the model",
        "Frame/parts.csv",
        first(is("make", "MAKE"), set("ids", "9999")),
        "making.frame_lists",
    );
    let sill = |r: &Row| &r["name"] == "Bed sill" && &r["kind"] == "rivet nut" && &r["M"] == "5";
    plant("sill hole 7.5 mm beside its screw", "Frame/holes.csv", first(sill, more("y", 7.5)), "making.frame_lists");
    plant(
        "program for a frame part that was replaced",
        "Programs/index.csv",
        first(is("machine", "Frame"), set("part", "095")),
        "making.frame_lists",
    ); // a shelf panel, ribbed sheet now
    plant(
        "program that leaves the table",
        "Programs/index.csv",
        first(any, set("travel_mm", "1200x100")),
        "making.travel",
    );
    plant("bar that stands too high", "Programs/index.csv", first(any, set("height_mm", "2436")), "making.travel");
    plant(
        "bearing pocket milled as deep as both bearings",
        "Outlines/index.csv",
        first(|r| r["note"].contains("11.95 in the program"), swap("note", "11.95", "12")),
        "making.pairs",
    );
    let spacer = |r: &Row| r["thread_part"].contains(" with J");
    plant(
        "thread cut through the spacer plate too",
        "Stages/fixings.csv",
        first(spacer, |r| {
            let k = ["x", "y", "z"][axis(&r["along"])];
            r.set(k, r.f(k) - 5.0 * r.f("into"));
        }),
        "making.double_threads",
    );
    plant(
        "head sunk into the spacer plate",
        "Stages/fixings.csv",
        first(spacer, set("clear_mm", "5")),
        "making.held_parts",
    );
    let beside = |r: &Row| r["thread_part"].starts_with("rail of ") && &r["kind"] == "new";
    plant(
        "bracket screw beside the plate of a drive",
        "Stages/fixings.csv",
        first(beside, |r| {
            let along = r["along"].to_string();
            ["x", "y", "z"].into_iter().filter(|k| *k != along).for_each(|k| r.set(k, r.f(k) + 40.0));
        }),
        "making.plate_screws",
    );
    plant(
        "screw through the idler of a belt loop",
        "Stages/fixings.csv",
        first(is("axis", "N03/Z2"), |r| {
            for (k, v) in
                [("along", "y"), ("into", "1"), ("x", "954.0"), ("y", "2057.0"), ("z", "862.25"), ("thread_mm", "8.0")]
            {
                r.set(k, v);
            }
        }),
        "making.idlers",
    );
    plant(
        "bracket whose screws sit in one spot",
        "Stages/fixings.csv",
        every(|r| {
            if &r["axis"] == "N07/Z8" {
                [("x", "850.0"), ("y", "2430.0"), ("z", "470.0")].into_iter().for_each(|(k, v)| r.set(k, v));
            }
        }),
        "making.twist",
    );
    let deep = |r: &Row| re(r"^J\d+$").is_match(&r["clear_part"]) && r.f("sunk_mm") > 10.0;
    plant(
        "head of a screw deep inside its bracket",
        "Stages/fixings.csv",
        first(deep, more("sunk_mm", -9.0)),
        "making.way_in",
    );
    plant(
        "brackets of all machines in one place",
        "Stages/adapters.csv",
        every(set("machine", "N01")),
        "making.pieces_apart",
    );
    plant(
        "part without a finish",
        "Machines/N07/parts.csv",
        first(is("make", "MAKE"), set("finish", "")),
        "making.finish_named",
    );

    // the simulated factory
    let is_servo = |r: &Row| r["item"].contains("servo") && r["item"].to_lowercase().contains("resistor");
    plant(
        "no braking resistor for the lift",
        "Electrical/terminals_to_buy.csv",
        first(is_servo, set("item", "")),
        "physics.stop_volts_servo",
    );
    plant("motors without brakes", "Electrical/drives.csv", every(set("brake", "no")), "physics.loads_fall");
    plant(
        "nothing brakes after a stop",
        "../physics/parameters.csv",
        every(|r| {
            // the contactors open at once, no friction, brakes do not grip
            if ["stop.contactor_s", "guide.friction", "guide.drag", "motor.drag_share", "brake.torque_share"]
                .contains(&&r["name"])
            {
                ["likely", "low", "high"].into_iter().for_each(|k| r.set(k, "0.001"));
            }
        }),
        "physics.stop_end",
    );
    plant(
        "door locks open after three seconds",
        "Electrical/Safety/logic.csv",
        first(is("name", "STILL"), set("value", "3")),
        "physics.stop_time",
    );
    plant(
        "motors that give half their torque",
        "../physics/parameters.csv",
        first(is("name", "motor.torque_share"), |r| {
            r.set("likely", "0.5");
            r.set("low", "0.4");
            r.set("high", "0.6");
        }),
        "physics.torque_likely",
    );
    plant(
        "feed of the oven in thin wire",
        "Electrical/feeds.csv",
        first(|r| r["feed"].contains("Oven"), set("cable_mm2", "0.75")),
        "physics.short_heat",
    );
    plant(
        "all supplies on one phase, first moment",
        "Electrical/circuits.csv",
        every(set("phase", "L1")),
        "physics.inrush",
    );
    plant(
        "cabinet with one weak fan",
        "Electrical/Cabinets/heat.csv",
        every(set("fans", "0.3")),
        "physics.cabinet_air",
    );
    plant(
        "camera of the placing machine finds marks badly",
        "../physics/parameters.csv",
        first(is("name", "place.camera_mm"), |r| {
            r.set("likely", "0.15");
            r.set("high", "0.2");
        }),
        "physics.placing",
    );

    plant(
        "frame that shakes ten times harder",
        "data/frame_sway.csv",
        every(times("per_N", 10.0)),
        "structure.frame_modes",
    );
    plant(
        "frame of the first line that shakes ten times harder",
        "data/frame_sway_first.csv",
        every(times("per_N", 10.0)),
        "structure.frame_first",
    );
    plant(
        "motor cell that starts ten times harder",
        "Motors/data/axes.csv",
        every(times("accel", 10.0)),
        "structure.frame_modes",
    );
    plant(
        "bars of the frame half as thick",
        "data/frame_strength.csv",
        every(|r| {
            if !r["no"].is_empty() {
                r.set("stress_MPa", r.f("stress_MPa") * 2.0)
            }
        }),
        "structure.first_strength",
    );
    plant(
        "frame of the first line with posts that stand loose",
        "data/frame_strength.csv",
        first(|r| &r["line"] == "first line" && r["no"].is_empty(), times("safety", 0.4)),
        "structure.first_tips",
    );
    plant(
        "rail pair without its steps",
        "Machines/N16/brackets.csv",
        keep(|r| !(&r["do"] == "shim" && r["note"].contains("N16/X1"))),
        "tolerance.rail_pairs",
    );
    plant(
        "second rail tightened at once",
        "Machines/N08/brackets.csv",
        every(|r| {
            let note = r["note"].replace("finger tight only", "tight");
            r.set("note", note);
        }),
        "tolerance.rail_pairs",
    );
    plant(
        "no shim foil bought",
        "inputs/prices.csv",
        keep(|r| !r["match"].to_lowercase().replace(' ', "").contains("shimfoil")),
        "tolerance.rail_pairs",
    );

    // the motors made in the Assembler and the cell that makes them
    let step = "Motors/inputs/step_motors.csv";
    let magnets = "Motors/inputs/magnet_motors.csv";
    plant("air gap of the made motors twice as wide", step, every(times("gap", 2.0)), "maker.torque_sure");
    plant("tooth of a made motor half as wide", magnets, every(times("tooth", 0.5)), "maker.steel_full");
    plant("thicker wire in every slot", step, every(times("wire", 1.25)), "maker.slot_fill");
    plant("magnets of a made motor a third as thick", magnets, every(times("magnet", 0.33)), "maker.magnet_safe");
    plant(
        "one kind of motor still bought",
        "Motors/inputs/replaces.csv",
        keep(|r| &r["made"] != "M57"),
        "maker.none_bought",
    );
    plant(
        "three actuators stay bought and nobody says why",
        "Motors/inputs/still_bought.csv",
        every(set("reason", "")),
        "maker.none_bought",
    );
    plant(
        "one actuator more stays bought than there are places",
        "Motors/inputs/still_bought.csv",
        every(more("pieces", 1.0)),
        "maker.none_bought",
    );
    let station = "Motors/inputs/stations.csv";
    plant(
        "the slides of the winding station keep their motors",
        "Motors/inputs/replaces.csv",
        keep(|r| &r["kind"] != "station slide"),
        "maker.none_bought",
    );
    plant("a former twice as wide", station, every(times("arm_mm", 2.0)), "maker.station_torque");
    plant(
        "a drive board 3 mm thicker",
        station,
        first(is("kind", "station turner"), set("extra_mm", "25")),
        "maker.station_room",
    );
    let (parts, shapes, screws) = ("Motors/data/parts.csv", "Motors/data/shapes.csv", "Motors/data/screws.csv");
    let (moves, axes) = ("Motors/data/moves.csv", "Motors/data/axes.csv");
    plant(
        "a wall of the motor cell stands 30 mm off",
        shapes,
        first(is("name", "Front wall"), |r| {
            more("y0", 30.0)(r);
            more("y1", 30.0)(r);
        }),
        "motorcell.overlap",
    );
    plant("screws of the motor cell 6 mm shorter", screws, every(more("long", -6.0)), "motorcell.screws");
    plant("nobody screws the press down", screws, keep(|r| !r["parts"].contains("Press deck")), "motorcell.loose");
    plant(
        "the needle goes through a pole",
        moves,
        every(|r| {
            let to = r["to"].replace("Wind C=-", "Wind C=0.");
            r.set("to", to);
        }),
        "motorcell.collisions",
    );
    plant(
        "the door stays shut",
        moves,
        every(|r| {
            let to = r["to"].replace("Door=160", "Door=0");
            r.set("to", to);
        }),
        "motorcell.collisions",
    );
    plant(
        "the cables of the press hang 60 mm lower",
        "Motors/data/loops.csv",
        first(is("group", "Press head"), shifted([0.0, 0.0, -60.0])),
        "motorcell.collisions",
    );
    plant(
        "the belt of the arm ends early",
        axes,
        // the hand does not go to the test station any more, so 266 mm of its way are spare
        first(is("axis", "Runner X"), more("high", -300.0)),
        "motorcell.reach",
    );
    plant(
        "the fingers close 2 mm too little",
        moves,
        every(|r| {
            if &r["act"] == "take" && r["to"].contains("finger") {
                let v = num(r["to"].rsplit('=').next().unwrap()) + 2.0;
                r.set("to", format!("Runner finger 1={v};Runner finger 2={v}"));
            }
        }),
        "motorcell.empty_grip",
    );
    plant("the cell is three times as heavy", parts, every(times("kg", 3.0)), "motorcell.shelf");
    plant("the axes of the cell start ten times as hard", axes, every(times("accel", 10.0)), "motorcell.torque");
    plant("coil heads twice as high", "Motors/data/pieces.csv", every(times("head", 2.0)), "motorcell.coil_heads");
    plant("a motor three times as heavy", "Motors/data/pieces.csv", every(times("kg", 3.0)), "motorcell.grip_force");
    let process = "Motors/inputs/process.csv";
    let value = |name: &'static str, k: f64| first(is("name", name), times("value", k));
    plant("a laser with a third of the power", process, value("laser_W", 0.33), "motormaking.cut_power");
    plant("a press with half of the force", process, value("press_N", 0.5), "motormaking.bond_pressure");
    plant("a press that pushes twice as hard", process, value("press_N", 2.0), "motormaking.press_rails");
    plant("hot plates 30 °C hotter", process, value("plate_C", 1.13), "motormaking.plates");
    plant("a stack that cools five times as fast", process, value("cool_W_m2K", 5.0), "motormaking.powder_heat");
    plant("a wheel that takes four times as much", process, value("grind_mm3_s", 4.0), "motormaking.grind_power");
    plant("a nozzle twice as wide", process, value("nozzle", 2.0), "motormaking.air");
    plant("a mist nozzle of 1 mm in the mill cell", process, value("mist_mm", 2.5), "motormaking.air_low");
    plant("a laser that takes 4 kW", process, value("laser_mains_W", 1.45), "motormaking.power");
    plant("a laser with the beam of a thick fibre", process, value("laser_m2", 5.0), "motormaking.focus");
    plant("needles without a blade", "Motors/inputs/needles.csv", every(set("blade", "0")), "motormaking.needle_free");
    plant("an air gap of 0.03 mm", step, every(times("gap", 0.5)), "motormaking.rotor_free");
    let cooling = "Motors/data/cooling.csv";
    plant("stators that go warm to the wheel", cooling, every(times("seconds", 0.5)), "motormaking.grind_heat");
    plant("a person beside a hot stator", cooling, every(times("hot_s", 0.5)), "motormaking.hand_heat");
    plant("a dent below every stack", process, value("under_mm", 5.0), "motormaking.grind_heat");
    plant("powder that cures for two hours", process, value("cure_s", 4.0), "motormaking.set_days");
    plant(
        "electronics of own motors at four times the price",
        "Motors/inputs/motor_parts.csv",
        every(times("electronics", 4.0)),
        "motormaking.price_set",
    );
    plant(
        "four times as many drives for the cell",
        "Motors/inputs/starters.csv",
        every(times("drive", 4.0)),
        "motormaking.paid",
    );
    plant(
        "a laser at twice the price",
        parts,
        first(is("name", "Laser source"), times("usd", 2.0)),
        "motormaking.paid",
    );

    // the box of its laser
    let box_ = "Motors/data/shapes.csv";
    plant(
        "a wall of the laser box that ends 12 mm above the shelf",
        box_,
        first(is("name", "West wall"), set("z0", "927")),
        "laserbox.light",
    );
    plant("a mirror 3 mm beside the beam", box_, first(is("name", "Bridge mirror"), more("z0", 6.0)), "laserbox.beam");
    plant("a scrap drawer of thin sheet", box_, first(is("name", "Drawer floor"), more("z0", 6.5)), "laserbox.stop");
    plant(
        "a channel for the cables half as high",
        box_,
        first(is("name", "Back channel"), more("z1", -110.0)),
        "laserbox.ducts",
    );
    plant("carriages that tilt twice as much", process, value("stage_tilt_mrad", 2.0), "laserbox.tilt");
    plant("a fibre that needs a bend of 300 mm", process, value("fibre_bend_mm", 1.5), "laserbox.bend");
    plant("a draught that needs twice the air at the door", process, value("door_air_m_s", 2.0), "laserbox.smoke");
    plant("scrap that lies five times as loose", process, value("scrap_fill", 0.2), "laserbox.drawer");

    // the mill cell
    let (parts, shapes, screws) = ("Mill/data/parts.csv", "Mill/data/shapes.csv", "Mill/data/screws.csv");
    let (moves, axes) = ("Mill/data/moves.csv", "Mill/data/axes.csv");
    plant(
        "a rail seat of the mill cell 3 mm too high",
        shapes,
        first(is("name", "Y rail seat"), more("z1", 3.0)),
        "millcell.overlap",
    );
    plant("screws of the mill cell 6 mm shorter", screws, every(more("long", -6.0)), "millcell.screws");
    plant(
        "nobody screws the walls to the table",
        screws,
        keep(|r| !r["parts"].contains("Table wall")),
        "millcell.loose",
    );
    plant(
        "the hatch of the mill cell stays shut",
        moves,
        every(|r| {
            let to = r["to"].replace("Hatch=100", "Hatch=0");
            r.set("to", to);
        }),
        "millcell.collisions",
    );
    plant(
        "cutters 30 mm longer than the moves know",
        "Mill/data/pieces.csv",
        every(times("long", 1.6)),
        "millcell.collisions",
    );
    plant("the beam of the mill ends early", axes, first(is("axis", "X"), more("low", 80.0)), "millcell.reach");
    plant(
        "a tab of the chip bin that is 1 mm too short",
        shapes,
        first(is("name", "Chip bin tab"), more("y0", 1.0)),
        "millcell.bin_code",
    );
    plant(
        "a tab of the chip bin that touches its switch",
        shapes,
        first(is("name", "Chip bin tab"), more("y0", -1.0)),
        "millcell.bin_code",
    );
    plant(
        "a tall foot behind the switches of the chip bin",
        shapes,
        first(is("name", "Chip rack foot"), more("z1", 320.0)),
        "millcell.bin_code_clear",
    );
    let shapes = "Extractor/data/shapes.csv";
    let screws = "Extractor/data/screws.csv";
    plant("a fan motor 3 mm too low", shapes, first(is("name", "Fan motor"), more("z0", -3.0)), "extractor.overlap");
    plant("screws of the extractor 9 mm shorter", screws, every(more("long", -9.0)), "extractor.screws");
    plant("nobody screws the fan motor on", screws, keep(|r| !r["parts"].contains("Fan motor")), "extractor.loose");
    plant(
        "a wheel that turns through the outlet wall",
        shapes,
        first(is("name", "Fan wheel"), times("r", 2.2)),
        "extractor.collisions",
    );
    plant(
        "a wheel that may not turn",
        "Extractor/data/axes.csv",
        first(is("axis", "Wheel"), times("high", 0.5)),
        "extractor.reach",
    );
    let fast = "Motors/inputs/fast.csv";
    let value = |name: &'static str, k: f64| first(is("name", name), times("value", k));
    let fans = "Motors/inputs/fans.csv";
    plant(
        "a fan that was measured wrong at one speed",
        "Motors/proof/fan.csv",
        every(|r| {
            if &r["rpm"] == "1800" {
                times("rpm", 1.1)(r);
            }
        }),
        "fast.fan_laws",
    );
    plant("hoses 80 mm wide", "Motors/inputs/air.csv", every(times("pipe_mm", 0.8)), "fast.fan_air");
    plant("fans that turn a tenth faster", fans, every(times("rpm", 1.1)), "fast.fan_torque");
    plant(
        "a drive that uses two thirds of the voltage",
        "Motors/inputs/magnet_motors.csv",
        every(times("use", 0.85)),
        "fast.fan_volts",
    );
    plant("fan motors on a plate without air", fast, value("fan_body_K_W", 3.0), "fast.fan_heat");
    plant("wheels of a metal half as strong", fast, value("wheel_MPa", 0.5), "fast.fan_wheel");
    plant("a drive with 60 A for the spindle", fast, value("drive_A", 0.86), "fast.spindle_torque");
    plant(
        "a supply with 36 V for the spindle",
        "Motors/inputs/magnet_motors.csv",
        every(times("supply_V", 0.75)),
        "fast.spindle_volts",
    );
    plant("a drive that ends at 500 Hz", fast, value("drive_Hz", 0.71), "fast.spindle_slow");
    plant("a spindle motor whose resin has air in it", fast, value("resin_W_mK", 0.15), "fast.spindle_heat");
    plant("a supply with 1,000 W for the spindle", fast, value("supply_W", 0.66), "fast.spindle_power");
    let spindle = "Mill/inputs/spindle.csv";
    let value = |name: &'static str, k: f64| first(is("name", name), times("value", k));
    plant("glue that is half as strong", spindle, value("glue_MPa", 0.5), "fast.spindle_glue");
    plant("a band of a weaker fibre", spindle, value("band_MPa", 0.2), "fast.spindle_band");
    let shaft = "Mill/inputs/spindle_shaft.csv";
    plant("rear bearings of the spindle a tenth as stiff", spindle, value("rear_N_m", 0.1), "fast.spindle_critical");
    plant("a spindle shaft 5 mm thinner", shaft, every(more("outer", -5.0)), "fast.spindle_stiff");
    plant("bearings for half of the speed", spindle, value("bearing_ndm", 0.5), "fast.spindle_bearings");
    plant("disc springs of thinner sheet", spindle, value("spring_thick", 0.8), "fast.spindle_grip");
    plant("only one piston lets the tool go", spindle, value("pistons", 0.5), "fast.spindle_release");
    plant("half as many disc springs", spindle, value("springs", 0.5), "fast.spindle_springs");
    plant(
        "a bought extractor that nobody has on the list",
        "Motors/inputs/hidden.csv",
        keep(|r| !r["match"].contains("extractor for fumes")),
        "fast.none_hidden",
    );
    plant(
        "the spindle motor is not on the list of own motors",
        "Motors/inputs/replaces.csv",
        keep(|r| &r["made"] != "M60S"),
        "maker.none_bought",
    );
    let depths = "Mill/data/depths.csv";
    plant("slots a quarter deeper than is safe", depths, every(times("d100", 1.25)), "chatter.depths");
    plant("no reserve left in the depths for a softer machine", depths, every(times("d35", 1.6)), "chatter.bad_day");
    plant("slots four times as deep", depths, every(times("d100", 4.0)), "chatter.in_time");
    plant(
        "cutters that stick out 30 mm more",
        "Mill/inputs/cutters.csv",
        every(more("out", 30.0)),
        "chatter.stiffness",
    );
    let process = "Mill/inputs/process.csv";
    let value = |name: &'static str, k: f64| first(is("name", name), times("value", k));
    plant("a spindle with half of the torque", process, value("spindle_Nm", 0.5), "milling.torque");
    plant("disc springs that hardly pull at the tool holder", spindle, value("pull_N", 0.25), "milling.cone_seat");
    plant("a spindle with half of the power", process, value("spindle_W", 0.5), "milling.spindle_W");
    plant("a worm that rubs twice as much", process, value("worm_eff", 0.5), "milling.clamp");
    plant("a spindle for two circuits on one", process, value("spindle_W", 1.5), "milling.power");
    plant("a floor of a third of the thickness", process, value("floor_mm", 0.33), "milling.floor");
    plant("the axes of the mill start ten times as hard", axes, every(times("accel", 10.0)), "milling.axes");
    plant("axes of the mill cell at a sixth of their speed", axes, every(times("speed", 0.17)), "milling.handling");
    plant("walls that may give way twice as far", process, value("off_mm", 2.0), "milling.accuracy");
    plant("a pallet is forgotten", "Mill/data/pallets.csv", keep(|r| &r["pallet"] != "1"), "milling.pallets");
    plant("every blank is probed for six minutes", process, value("probe_s", 26.0), "milling.days");
    plant(
        "only a third of the parts fit into the cell",
        "Mill/data/reach.csv",
        every(|r| {
            if &r["result"] == "made in the cell" {
                times("pieces", 0.33)(r);
            }
        }),
        "milling.share",
    );
    plant("blanks eight times as thick", "Mill/data/work.csv", every(times("cut_mm3", 8.0)), "milling.chips");
    plant("cutters that wear out four times as fast", process, value("wear_h_steel", 0.25), "milling.wear");
    plant("programs with cuts deeper than the machine can bear", depths, every(times("d100", 0.5)), "milling.calm");
    plant("walls that must be twice as true", process, value("off_mm", 0.5), "milling.aside");
    plant("cutters a tenth as strong", process, value("cutter_MPa", 0.08), "milling.bending");
    plant("the plan counts half of the time", "Mill/data/work.csv", every(times("seconds", 0.5)), "milling.time");
    plant(
        "one program cuts into the part",
        "Mill/data/work.csv",
        first(any, set("over_mm3", "50")),
        "milling.too_much",
    );
    plant("the cell at three times the price", parts, every(times("usd", 3.0)), "milling.saving");
    plant(
        "breakdowns make the plan a fifth longer",
        "Mill/data/saving.csv",
        every(times("days_p95", 1.2)),
        "milling.build_days",
    );
    let proof = "Mill/data/proof.csv";
    // many programs, so that some of them stand on a pallet in every plan
    let one = || |r: &Row| r["program"].ends_with("_o_zp.nc");
    plant(
        "a cutter digs in too deep",
        proof,
        every(on(one(), set("faults", "E10: 9.00 mm in one pass"))),
        "milling.programs",
    );
    plant("a program of the plan was never played", proof, keep(move |r| !one()(r)), "milling.programs");
    plant(
        "a program goes too deep into one part",
        proof,
        every(on(one(), set("over_mm3", "50"))),
        "milling.same_shape",
    );
    plant(
        "a program leaves a corner",
        proof,
        every(on(one(), |r| r.set("left_mm3", 0.06 * r.f("cut_mm3") + 21.0))),
        "milling.left",
    );
    plant(
        "the programs changed after the proof",
        "Mill/data/work.csv",
        every(times("seconds", 1.1)),
        "milling.programs",
    );
    plant("clamps on the pallets with half of the force", process, value("clamp_N", 0.5), "milling.hold");
    // pallet, bars and clamps
    let pallet = "Mill/inputs/pallet.csv";
    let size = |name: &'static str, k: f64| first(is("name", name), times("value", k));
    let clamps = "Mill/data/clamps.csv";
    plant("a bar stands between two grooves", clamps, first(any, more("bar", 2.0)), "milling.clamp_places");
    let three = |r: &Row| r["clamps"].split_whitespace().any(|c| c.starts_with("3:")); // a row with three blanks
    plant(
        "a row has one clamp for all its blanks",
        clamps,
        first(three, set("clamps", "1:50")),
        "milling.clamp_places",
    );
    plant(
        "the screws of a bar miss their threads",
        clamps,
        every(set("screws", "80 160 240 320 400")),
        "milling.clamp_places",
    );
    plant(
        "high blanks stand under another pallet",
        "Mill/data/pallets.csv",
        every(set("empty_above", "0")),
        "milling.clamp_places",
    );
    plant("grooves half a millimetre wider", pallet, size("groove_wide", 1.24), "milling.clamp_strength");
    plant("threads in the pallet only 3 mm long", pallet, size("thread_mm", 0.23), "milling.clamp_strength");
    plant("a screw M5 of a bar turned with twice the force", pallet, size("bar_N", 2.0), "milling.clamp_strength");
    plant("clamp screws of 8 mm", pallet, size("screw_long", 0.67), "milling.clamp_strength");
    plant("a jaw with 1 mm of steel under its screw", pallet, size("dog_mm", 1.2), "milling.clamp_strength");
    plant("a key of a softer steel", pallet, size("key_Nm", 0.8), "milling.clamp_strength");
    plant("the screws of the bars at half of their force", pallet, size("bar_N", 0.5), "milling.bar_tips");
    plant("a jaw that moves less than from groove to groove", pallet, size("stroke", 0.7), "milling.clamp_stroke");
    plant("bars 1 mm higher", pallet, size("bar_high", 1.09), "milling.clamp_clear");
    plant("blanks a fifth higher", "Mill/data/work.csv", every(times("z", 1.2)), "milling.pallet_kg");
    let items = "Mill/inputs/more.csv";
    plant(
        "no lifting table at the hatch",
        items,
        keep(|r| &r["item"] != "lifting table at the hatch"),
        "milling.lifting",
    );
    plant("bars that slide on the pallet", pallet, size("joint", 0.01), "milling.pallet_bends");
    plant("too few bars", items, first(is("item", "bars with clamps"), times("pieces", 0.8)), "milling.clamp_stock");
    plant(
        "a screw of the front stop beside it",
        "Mill/pallet/data/screws.csv",
        first(any, more("y", -6.0)),
        "milling.pallet_drawn",
    );

    // the long mill
    plant("drills that push twice as hard as the motor of Z bears", process, value("drill_N", 2.0), "milling.axes");
    let (parts, axes) = ("LongMill/data/parts.csv", "LongMill/data/axes.csv");
    let (shapes, screws) = ("LongMill/data/shapes.csv", "LongMill/data/screws.csv");
    plant("a table tube 3 mm too high", shapes, first(is("name", "Table tube 2"), more("z1", 3.0)), "longmill.overlap");
    plant("screws of the long mill 6 mm shorter", screws, every(more("long", -6.0)), "longmill.screws");
    plant(
        "nobody screws the rack for angle heads on",
        screws,
        keep(|r| !r["parts"].contains("Rack comb")),
        "longmill.loose",
    );
    plant(
        "blanks 10 mm higher than the carriage lets pass",
        "LongMill/data/pieces.csv",
        every(|r| {
            if &r["piece"] == "work" && r.f("high") == 130.0 {
                more("high", 10.0)(r);
            }
        }),
        "longmill.collisions",
    );
    plant("the bridge stops before the rack", axes, first(is("axis", "Y"), more("low", 80.0)), "longmill.reach");
    let depths = "LongMill/data/depths.csv";
    plant("slots a quarter deeper than the long mill bears", depths, every(times("d100", 1.25)), "long_chatter.depths");
    plant("no reserve for a softer long mill", depths, every(times("d35", 1.6)), "long_chatter.bad_day");
    plant("slots eight times as deep in the long mill", depths, every(times("d100", 8.0)), "long_chatter.in_time");
    plant(
        "long necks that stick out 60 mm more",
        "LongMill/inputs/cutters.csv",
        every(more("out", 60.0)),
        "long_chatter.stiffness",
    );
    plant("the bridge starts ten times as hard", axes, every(times("accel", 10.0)), "long_milling.axes");
    plant("a bridge twice as fast", axes, first(is("axis", "Y"), times("speed", 2.0)), "long_milling.whip");
    plant(
        "bridge motors ten times as strong",
        "Motors/data/motors.csv",
        every(times("hold_Nm", 10.0)),
        "long_milling.one_side",
    );
    plant(
        "the disc of the long mill turns fifty times slower",
        axes,
        first(is("axis", "Disc"), times("speed", 0.02)),
        "long_milling.handling",
    );
    let head = "LongMill/inputs/angle_head.csv";
    plant("gears that get three times the shock", head, value("shock", 3.0), "long_milling.gears");
    plant("disc springs that hardly pull at an angle head", head, value("pull_N", 0.25), "long_milling.head_seat");
    plant("the pin of an angle head as thin as a needle", head, value("pin_mm", 0.08), "long_milling.head_pin");
    plant(
        "bearings of an angle head half as strong",
        head,
        value("bearing_static_N", 0.5),
        "long_milling.head_bearing",
    );
    let own = "LongMill/inputs/process.csv";
    plant("angle heads that turn a third faster", own, value("head_rpm", 1.33), "long_milling.gear_pace");
    plant("drills in an angle head that only rub", own, value("head_N", 0.6), "long_milling.end_feed");
    plant("walls of long parts that may give way twice as far", process, value("off_mm", 2.0), "long_milling.accuracy");
    plant("a spindle with half of the torque for long parts", process, value("spindle_Nm", 0.5), "long_milling.torque");
    plant(
        "disc springs that hardly pull at the holders of the long mill",
        "Mill/inputs/spindle.csv",
        value("pull_N", 0.25),
        "long_milling.cone_seat",
    );
    plant(
        "a spindle with half of the power for long parts",
        process,
        value("spindle_W", 0.5),
        "long_milling.spindle_W",
    );
    plant("a spindle on one circuit with the bridge", process, value("spindle_W", 1.5), "long_milling.power");
    let (loads, work) = ("LongMill/data/loads_of_the_bed.csv", "LongMill/data/work.csv");
    plant("a load of the bed is forgotten", loads, keep(|r| &r["load"] != "1"), "long_milling.loads");
    plant("long blanks probed for ten minutes", own, value("probe_s", 43.0), "long_milling.days");
    plant(
        "only a third of the long parts fit",
        "LongMill/data/reach.csv",
        every(|r| {
            if &r["result"] == "made in the long mill" {
                times("pieces", 0.33)(r);
            }
        }),
        "long_milling.share",
    );
    plant("blanks twice as heavy as planned", loads, every(times("kg", 2.0)), "long_milling.bed_load");
    plant("a table that has to carry three times as much", own, value("kg_most", 3.0), "long_milling.sag");
    plant("table plates of steel", parts, every(times("kg", 2.8)), "long_milling.lift");
    plant("long blanks eight times as thick", work, every(times("cut_mm3", 8.0)), "long_milling.trays");
    plant("a spindle that runs down five times as long", own, value("spindle_drag", 0.2), "long_milling.lock");
    plant("cuts deeper than the bridge can bear", depths, every(times("d100", 0.5)), "long_milling.calm");
    plant("walls of long parts that must be twice as true", process, value("off_mm", 0.5), "long_milling.aside");
    plant("long cutters a tenth as strong", process, value("cutter_MPa", 0.08), "long_milling.bending");
    plant("the plan of the long mill counts half of the time", work, every(times("seconds", 0.5)), "long_milling.time");
    plant("one program cuts into a long part", work, first(any, set("over_mm3", "50")), "long_milling.too_much");
    plant("clamps on the bed with half of the force", own, value("clamp_N", 0.5), "long_milling.hold");
    let (bed, clamps, near) =
        ("LongMill/inputs/bed.csv", "LongMill/data/bed_clamps.csv", "LongMill/data/near_sides.csv");
    let block = || is("held", "block");
    for (name, table, change) in [
        ("strips of the bed further apart than planned", bed, value("strip_each", 1.05)),
        ("a jaw as wide as a hand", bed, value("jaw_wide", 6.0)),
        ("one block more in the room between two blanks", bed, value("block_deep", 1.6)),
        ("second strips for half of the bars", bed, value("riser_strips", 0.5)),
        ("a fifth of the blocks lost", bed, value("blocks", 0.8)),
        ("a blank on the bed with one clamp less than its row says", clamps, first(any, set("strips", "40"))),
        ("thin blanks on the low strips, where short cutters hang in the air", clamps, every(set("up", "0"))),
        ("a nose that stops 7 mm higher", "LongMill/inputs/process.csv", value("nose_low", 1.1)),
        ("a spindle that ends 18 mm further left", "LongMill/inputs/process.csv", value("spindle_right", 0.97)),
        ("outlines wider than the way of the cutter", "LongMill/inputs/process.csv", value("width", 0.95)),
        ("a blank in a vice that the bed does not have", clamps, first(block(), set("held", "vice"))),
        ("a blank without a clamp", clamps, keep(|r| &r["what"] != "Programs/N01/005_xn.nc")),
        ("a blank 4 mm beside its groove", clamps, first(block(), more("x", 4.0))),
        ("a pallet that nobody puts on the bed", clamps, keep(|r| &r["what"] != "pallet 1")),
        // in the plan of today the nearest tool passes 32 mm beside the middle of a finger, which takes 35 mm with these corners
        ("fingers whose corners beside the plate stand out 6 mm", bed, value("finger_step", -2.0)),
        ("a pallet of the bed whose bar stands on no thread", "LongMill/data/clamps.csv", first(any, more("bar", 3.0))),
        ("tools that pass low along every long side", near, every(set("below_left", "0:3000"))),
    ] {
        plant(name, table, change, "long_milling.clamp_places");
    }
    plant("plates on the bed a third thinner", clamps, every(times("high", 0.66)), "long_milling.clamp_bears");
    plant("ribs of the blocks half as high", bed, value("rib_high", 0.5), "long_milling.clamp_strength");
    plant("fingers of thin sheet", bed, value("finger_high", 0.4), "long_milling.clamp_strength");
    let proof = "LongMill/data/proof.csv";
    let one = || |r: &Row| r["program"].ends_with("p.nc"); // many, so that some of them stand on the bed in every plan
    plant(
        "a cutter digs into a long blank",
        proof,
        every(on(one(), set("faults", "E10: 9.00 mm in one pass"))),
        "long_milling.programs",
    );
    plant("a program of the bed was never played", proof, keep(move |r| !one()(r)), "long_milling.programs");
    plant(
        "a program goes too deep into a long part",
        proof,
        every(on(one(), set("over_mm3", "50"))),
        "long_milling.same_shape",
    );
    plant(
        "a program leaves a corner of a long part",
        proof,
        every(on(move |r: &Row| one()(r) && r.f("cut_mm3") > 0.0, |r| r.set("left_mm3", 0.06 * r.f("cut_mm3") + 21.0))),
        "long_milling.left",
    );
    // long_milling.price fails today (finding F159), so no fault can turn it red
    let saving = "LongMill/data/saving.csv";
    let none = |column: &'static str, k: f64| {
        every(move |r| {
            if &r["mills"] == "0" {
                times(column, k)(r);
            }
        })
    };
    plant("a line without used mills needs an eighth more pay", saving, none("pay_usd", 1.125), "long_milling.pay");
    plant(
        "a line without used mills takes a quarter longer",
        saving,
        none("days_p95", 1.25),
        "long_milling.build_days",
    );
    plant("three times as many parts for a milling shop", saving, none("ordered_h", 3.0), "long_milling.ordered");
    all.extend(lathe());
    all.extend(gauge());
    all.extend(lift());
    all.extend(axis_cell());
    all.extend(rail_board());
    all.extend(models::distance::faults());
    all.extend(models::light_gate::faults());
    all.extend(models::metal_switch::faults());
    all.extend(models::force_button::faults());
    all.extend(models::calibrator::faults());
    all
}

/// Faults of our own linear unit and of the lathe cell, design/Linear and design/Lathe.
fn lathe() -> Vec<Fault> {
    let mut all = vec![];
    let mut plant = |name, table, change, notices| {
        all.push(Fault { name, table, change: Edit::Rows(change), notices });
    };
    let (shapes, screws) = ("Linear/data/shapes.csv", "Linear/data/screws.csv");
    let to = |a: &'static str, b: &'static str| {
        every(move |r| {
            let to = r["to"].replace(a, b);
            r.set("to", to);
        })
    };
    plant("a motor block 3 mm too low", shapes, first(is("name", "Motor block"), more("z0", -3.0)), "linear.overlap");
    plant("screws of the linear unit 6 mm shorter", screws, every(more("long", -6.0)), "linear.screws");
    plant("nobody screws the end block on", screws, keep(|r| !r["parts"].contains("End block")), "linear.loose");
    plant(
        "nobody screws on the end block of the X screw of the mill cell",
        "Mill/data/screws.csv",
        keep(|r| !r["parts"].contains("X end block")),
        "millcell.loose",
    );
    plant(
        "a carriage that runs into the end block",
        "Linear/data/moves.csv",
        to("Travel=210", "Travel=260"),
        "linear.collisions",
    );
    plant("a linear unit with less stroke", "Linear/data/axes.csv", first(any, more("high", -30.0)), "linear.reach");
    plant(
        "an axis with too much load gets our own unit",
        "Linear/data/choice.csv",
        first(is("own", "no"), set("own", "yes")),
        "linear.choice",
    );
    let unit = "Linear/inputs/unit.csv";
    let value = |name: &'static str, k: f64| first(is("name", name), times("value", k));
    let moments = "Stages/moments.csv";
    plant("wheels that touch on a shorter line", unit, value("flank_mm", 0.8), "linear.pressure");
    plant("weaker bearings in the wheels", unit, value("bearing_C", 0.7), "linear.wheels");
    plant("wheels that live half as long", unit, value("dualvee_km", 0.5), "linear.wheels_dualvee");
    plant("loads that twist the carriages four times as hard", moments, every(times("yaw_Nm", 4.0)), "linear.give");
    plant("loads that bend the studs three times as hard", moments, every(times("yaw_Nm", 3.0)), "linear.stud");
    plant("nuts that rub twice as much", unit, value("nut_mu", 2.0), "linear.torque");
    plant("threads half as deep", unit, value("thread_deep", 0.5), "linear.nut_pressure");
    plant("a plastic that wears twice as fast", unit, value("nut_wear", 2.0), "linear.nut_hours");
    plant("screws half as long again", "data/stages.csv", every(times("rail_mm", 1.5)), "linear.whip");
    plant("wheels that run out three times as much", unit, value("wheel_um", 3.0), "linear.preload");
    plant("no reserve for a warm day", unit, value("preload_more", 0.8), "linear.preload_high");
    plant("studs twice as soft as the table says", unit, value("soft_N_um", 2.0), "linear.springs");

    let (shapes, screws) = ("Lathe/data/shapes.csv", "Lathe/data/screws.csv");
    let (moves, axes) = ("Lathe/data/moves.csv", "Lathe/data/axes.csv");
    plant(
        "a front plate of the turret 6 mm too thick",
        shapes,
        first(is("name", "Turret front plate"), more("x0", -6.0)),
        "turning.overlap",
    );
    plant("screws of the lathe cell 6 mm shorter", screws, every(more("long", -6.0)), "turning.screws");
    plant("nobody screws the turret on", screws, keep(|r| !r["parts"].contains("Turret housing")), "turning.loose");
    plant("the rest stays at the bar", moves, to("Rest=124", "Rest=0"), "turning.collisions");
    plant(
        "the bow of cables behind the wheel turns the other way",
        "Lathe/data/loops.csv",
        first(is("group", "B"), |r| r.set("shape", r["shape"].replacen("180 180", "180 -180", 1))),
        "turning.collisions",
    );
    plant("the bed of the lathe ends early", axes, first(is("axis", "Z"), more("low", 40.0)), "turning.reach");
    plant("a lathe cell half as heavy again", "Lathe/data/on_shelf.csv", every(times("kg", 1.5)), "turning.shelf");
    let bill = "Linear/data/bill.csv";
    plant("a bar longer than the lathe", bill, every(times("shaft_mm", 1.1)), "turning.longest");
    let process = "Lathe/inputs/process.csv";
    plant("a rib so wide that no steel stays", process, value("rib_mm", 1.4), "turning.land");
    plant("a rib that is too low", process, value("rib_high_mm", 0.7), "turning.clear");
    plant("a blunt wheel that burns the steel", process, value("energy_J", 1.7), "turning.burn");
    plant("a wheel that pushes four times as hard", process, value("normal", 4.0), "turning.push");
    plant("a last cut that is four times as deep", process, value("last_mm", 4.0), "turning.give");
    plant("steel turned half as deep again", process, value("cut_steel_mm", 1.5), "turning.chatter");
    plant("a boring bar twice as long", process, value("bore_long_mm", 2.0), "turning.bore");
    plant("a gauge three times as rough", process, value("gauge_mm", 3.0), "turning.seat");
    plant("a loose belt between motor and work", process, value("angle_deg", 6.0), "turning.lead");
    plant("the axes of the lathe start ten times as hard", axes, every(times("accel", 10.0)), "turning.axes");
    plant("drills of 11 mm in steel", process, value("drill_mm", 1.4), "turning.torque");
    plant("a wheel half as fast again", process, value("wheel_ms", 1.5), "turning.burst");
    plant("ten times the coolant", process, value("coolant_l", 10.0), "turning.tray");
    let duty = "Motors/made/duty.csv";
    let parts = "Lathe/data/parts.csv";
    plant("one pump for the wheel of the lathe", parts, keep(|r| &r["name"] != "Coolant pump 2"), "turning.coolant");
    plant(
        "a filter that lets half as much through",
        duty,
        first(is("key", "coolant_flow"), times("gives", 0.5)),
        "turning.coolant",
    );
    plant("ways that are ground twice as fast", process, value("way_ms", 2.0), "turning.coolant");
    plant(
        "the tools of the lathe without their pump",
        parts,
        keep(|r| &r["name"] != "Tool coolant pump"),
        "turning.coolant_tools",
    );
    plant(
        "drills that run faster than their jet allows",
        "Lathe/inputs/turned.csv",
        value("drill_watts", 1.4),
        "turning.coolant_tools",
    );
    plant("a bore half as wide for the turning tools", process, value("coolant_turn_mm", 0.5), "turning.coolant_tools");
    plant(
        "a third of the coolant",
        duty,
        first(is("key", "coolant_flow"), times("gives", 0.33)),
        "turning.coolant_rise",
    );
    plant("a nozzle that is twice as wide", process, value("coolant_nozzle_mm", 2.0), "turning.jet");
    plant("a wheel that takes 25 times as much", process, value("work_ms", 25.0), "turning.power");
    let work = "Lathe/data/work.csv";
    plant("a work list that is a tenth too short", work, every(times("cell_min", 0.9)), "turning.list");
    plant("a lathe cell that stands still half of the time", process, value("ready", 0.5), "turning.time");
    plant("wheels that wear three times as fast", process, value("wear_ratio", 0.3), "turning.wheels");
    plant("bought units at two thirds of the price", bill, every(times("bought_usd", 0.65)), "turning.parts_price");
    plant("five hours for each linear unit", process, value("unit_people_min", 5.0), "turning.saving");
    plant("an own unit that is not in the bill", bill, keep(|r| &r["axis"] != "E-Linear/Y2"), "turning.count");
    plant(
        "the motor of the lathe carriage is not on the list of own motors",
        "Motors/inputs/replaces.csv",
        keep(|r| &r["bought"] != "lathe cell M57"),
        "maker.none_bought",
    );
    all
}

/// Faults of the gauge cell, design/Gauge.
fn lift() -> Vec<Fault> {
    let mut all = vec![];
    let mut plant = |name, table, change, notices| {
        all.push(Fault { name, table, change: Edit::Rows(change), notices });
    };
    let (shapes, screws, held) = ("Lift/data/shapes.csv", "Lift/data/screws.csv", "Lift/data/held.csv");
    let (axes, places) = ("Lift/data/axes.csv", "Lift/inputs/places.csv");
    let process = "Lift/inputs/process.csv";
    let value = |name: &'static str, k: f64| first(is("name", name), times("value", k));
    // one body of the lift wider, thinner or higher
    let body = |part: &'static str, what: &'static str, side: &'static str, by: f64| {
        every(move |r| {
            if r["name"].ends_with(part) && &r["what"] == what {
                let z = r.f(side) + by;
                r.set(side, format!("{z}"));
            }
        })
    };
    plant("a beam of the lift that runs into the mast", shapes, body("beam", "add", "x1", 30.0), "lifting.overlap");
    plant("screws of the lift 14 mm shorter", screws, every(more("long", -14.0)), "lifting.screws");
    plant("nobody welds the arms of the lift on", held, keep(|r| !r["part"].contains(" arm")), "lifting.loose");
    plant(
        "the gear lift goes 90 mm too high for the opening",
        "Lift/data/around.csv",
        every(|r| {
            if &r["of"] == "guard" {
                let y = r.f("y0") - 20.0;
                r.set("y0", format!("{y}"));
                let x = r.f("x1") + 12.0;
                r.set("x1", format!("{x}"));
            }
        }),
        "lifting.collisions",
    );
    plant("a mast that ends early", axes, every(more("high", -40.0)), "lifting.reach");
    plant("shoes with three times the play", process, value("shoe_play_mm", 3.0), "lifting.level");
    plant(
        "arms as low as a flat bar",
        shapes,
        every(|r| {
            if r["name"].contains(" arm") && &r["what"] == "add" {
                r.set("z0", "883");
            }
        }),
        "lifting.lean",
    );
    plant("a mast that nobody ties to the frame", process, value("tie_N_per_m", 0.001), "lifting.sway");
    plant("shoes that stick", process, value("shoe_friction", 8.0), "lifting.torque");
    plant("a thread with too much oil", process, value("friction_low", 0.6), "lifting.stays");
    plant("a screw with two starts", process, value("pitch_mm", 2.0), "lifting.climb");
    plant("a nut of tin", process, value("bronze_MPa", 0.1), "lifting.nut");
    plant("a lift that runs twice as fast", axes, every(times("speed", 2.0)), "lifting.whip");
    plant("a catch nut like a washer", shapes, body("catch nut", "add", "z1", -14.0), "lifting.catch");
    plant("a door that reaches 800 mm higher", shapes, body("door", "add", "z1", 800.0), "lifting.reach_in");
    plant("a tray for two people", places, every(more("most_kg", 6.0)), "lifting.hand");
    plant("four people lean on it", process, value("lean_N", 4.0), "lifting.stand");
    plant(
        "bought parts of the lift at twice the price",
        "Lift/data/parts.csv",
        every(|r| {
            if !r["usd"].is_empty() {
                times("usd", 2.0)(r)
            }
        }),
        "lifting.price",
    );
    plant("a lift that creeps", axes, every(times("speed", 0.6)), "lifting.trip");
    all
}

fn gauge() -> Vec<Fault> {
    let mut all = vec![];
    let mut plant = |name, table, change, notices| {
        all.push(Fault { name, table, change: Edit::Rows(change), notices });
    };
    let (shapes, screws) = ("Gauge/data/shapes.csv", "Gauge/data/screws.csv");
    let (moves, axes) = ("Gauge/data/moves.csv", "Gauge/data/axes.csv");
    let process = "Gauge/inputs/process.csv";
    let value = |name: &'static str, k: f64| first(is("name", name), times("value", k));
    plant(
        "ribs of the tool plate 20 mm higher",
        shapes,
        every(|r| {
            if r["name"].starts_with("Tool plate rib") {
                let z = r.f("z1") + 20.0;
                r.set("z1", format!("{z}"));
            }
        }),
        "gauging.overlap",
    );
    plant("screws of the gauge cell 6 mm shorter", screws, every(more("long", -6.0)), "gauging.screws");
    plant(
        "nobody screws the stand of the cutter on",
        screws,
        keep(|r| !r["parts"].contains("Cutter stand")),
        "gauging.loose",
    );
    plant(
        "the back pad stays where it is",
        moves,
        every(|r| {
            let to = r["to"].replace("Pad=4", "Pad=40");
            r.set("to", to);
        }),
        "gauging.collisions",
    );
    plant("the bed of the gauge cell ends early", axes, first(is("axis", "X"), more("high", -60.0)), "gauging.reach");
    plant("a gauge cell half as heavy again", "Gauge/data/on_shelf.csv", every(times("kg", 1.5)), "gauging.shelf");
    plant(
        "a hook of the hatch bar that stands 20 mm beside its place",
        shapes,
        every(|r| {
            if &r["name"] == "Lock bar" && r.f("z1") == 1418.0 && r.f("x0") > 5390.0 && r.f("x0") < 5440.0 {
                more("x0", 20.0)(r);
                more("x1", 20.0)(r);
            }
        }),
        "gauging.hooks",
    );
    plant(
        "an arm of the key made of 0.7 mm sheet",
        shapes,
        every(|r| {
            if &r["name"] == "Key arm" {
                more("y1", -4.3)(r);
            }
        }),
        "gauging.pull",
    );
    plant(
        "a hatch bar of half the thickness",
        shapes,
        every(|r| {
            if &r["name"] == "Lock bar" && &r["what"] == "add" {
                more("y0", 3.0)(r);
            }
        }),
        "gauging.pull",
    );
    plant("pads with a film of oil", process, value("friction", 0.6), "gauging.hold");
    plant("a screw of the jaws that slides too well", process, value("screw_mu", 0.6), "gauging.lock");
    plant("a cone that runs 0.14 mm too far beside the edge", process, value("beside_mm", 1.05), "gauging.edge_low");
    plant("a cone that stands 0.1 mm too far out", process, value("cone_mm", 1.034), "gauging.edge_high");
    plant("a cell that measures while the shelf shakes", process, value("quiet_mms2", 2.0), "gauging.sway");
    plant(
        "neighbours that work twice as hard",
        "data/frame_sway.csv",
        every(times("usual_mm_s2", 2.0)),
        "gauging.quiet",
    );
    plant("an arm that touches without a rest", process, value("settle_s", 0.5), "gauging.settle");
    plant("a probe five times as rough", process, value("probe_um", 5.0), "gauging.measure");
    plant("a cell that passes sizes right up to the limit", process, value("guard", 0.5), "gauging.passed");
    plant("parts whose sizes scatter half as much again", process, value("spread", 0.67), "gauging.again");
    plant(
        "rings and axes three times as inexact",
        process,
        every(|r| {
            if ["master_um", "pitch_urad", "yaw_urad", "z_um", "flat_um"].contains(&&r["name"]) {
                let v = r.f("value") * 3.0;
                r.set("value", format!("{v}"));
            }
        }),
        "gauging.lines",
    );
    plant("three times the drift between master and part", process, value("drift_um", 3.0), "gauging.twice");
    plant("a blunt cone that pushes four times as hard", process, value("press_steel", 4.0), "gauging.push");
    plant("a cutter that is fed ten times as fast", process, value("feed_steel", 10.0), "gauging.cutter");
    plant("jaws that press half as hard again", process, value("grip_N", 1.5), "gauging.axes");
    plant("a filter that is full", process, value("suction_m3h", 0.3), "gauging.dust");
    plant("an arm that is half as fast", axes, every(times("speed", 0.5)), "gauging.pace");
    plant(
        "a work list of the gauge cell that is a tenth too short",
        "Gauge/data/work.csv",
        every(times("cell_s", 0.9)),
        "gauging.list",
    );
    plant("a gauge cell that stands still most of the time", process, value("ready", 0.2), "gauging.time");
    plant(
        "rings, drives and control at twice the price",
        "Gauge/inputs/more.csv",
        every(times("usd", 2.0)),
        "gauging.parts_price",
    );
    plant(
        "a gauge cell that saves only half of the pay",
        "Gauge/data/saving.csv",
        first(is("case", "gauge cell"), more("pay_usd", 3000.0)),
        "gauging.saving",
    );
    plant(
        "the motor of the gauge cell bed is not on the list of own motors",
        "Motors/inputs/replaces.csv",
        keep(|r| &r["bought"] != "gauge cell M57"),
        "maker.none_bought",
    );
    all
}

/// Faults of the axis cell, design/Axis.
fn axis_cell() -> Vec<Fault> {
    let mut all = vec![];
    let mut plant = |name, table, change, notices| {
        all.push(Fault { name, table, change: Edit::Rows(change), notices });
    };
    let (shapes, screws) = ("Axis/data/shapes.csv", "Axis/data/screws.csv");
    let (moves, axes) = ("Axis/data/moves.csv", "Axis/data/axes.csv");
    let (process, more_) = ("Axis/inputs/process.csv", "Axis/inputs/more.csv");
    let value = |name: &'static str, k: f64| first(is("name", name), times("value", k));
    plant(
        "the sill of the axis cell 30 mm wider",
        shapes,
        every(|r| {
            if &r["name"] == "Sill" && &r["what"] == "add" {
                let x = r.f("x1") + 30.0;
                r.set("x1", format!("{x}"));
            }
        }),
        "fitting.overlap",
    );
    plant("screws of the axis cell 6 mm shorter", screws, every(more("long", -6.0)), "fitting.screws");
    plant(
        "a plug in the sill of the axis cell 8 mm too thin, so its screws squeeze the tube",
        shapes,
        every(|r: &mut Row| {
            if &r["name"] == "Sill plug south" {
                r.set("z0", "2345".to_string());
            }
        }),
        "fitting.screws",
    );
    plant(
        "nobody screws the south leg of the portal on",
        screws,
        keep(|r| !r["parts"].contains("Portal leg south")),
        "fitting.loose",
    );
    plant(
        "jaws that go 12 mm too deep",
        moves,
        every(|r| {
            let to = r["to"].replace("Gripper=-44", "Gripper=-56");
            r.set("to", to);
        }),
        "fitting.collisions",
    );
    plant(
        "the way of the tools of the axis cell ends early",
        axes,
        first(is("axis", "Y"), more("high", -60.0)),
        "fitting.reach",
    );
    plant("an axis cell half as heavy again", "Axis/data/on_shelf.csv", every(times("kg", 1.6)), "fitting.weight");
    plant(
        "a table that runs half a metre further to the left",
        axes,
        first(is("axis", "X"), more("low", -500.0)),
        "fitting.feet",
    );
    plant("a lift that stops twice as inexactly", process, value("step_lift_mm", 2.0), "fitting.step");
    plant("screws M5 for the drivers of the axis cell", process, value("most_Nm", 1.96), "fitting.driver");
    plant("a torque ring with a zero that wanders", process, value("ring_zero_Nm", 4.0), "fitting.torque");
    plant("screws that hang three times as much askew", process, value("wobble_deg", 3.0), "fitting.aim");
    plant("nobody looks how high a head stands", process, value("height_limit_mm", 8.0), "fitting.bad_screws");
    plant("nests that are three times as uneven", process, value("nest_tilt_mm", 4.0), "fitting.wedge");
    plant("bearings that need twice the force", process, value("press_N", 2.0), "fitting.press");
    plant("trays that drag five times as hard", process, value("tray_friction", 5.0), "fitting.axes");
    plant("jaws with a film of oil", process, value("friction", 0.6), "fitting.grip");
    plant("jaws in line with the driver, so that nothing presses", process, value("beside_um", 0.0), "fitting.closed");
    plant("a crooked edge in the nest of the rails", process, value("edge_um", 5.0), "fitting.straight");
    plant("rails that are bent twice as much", process, value("bow_mm", 2.0), "fitting.bent");
    plant("a frame that shakes a hundred times as hard", process, value("shake_mms2", 100.0), "fitting.sway");
    plant("a run-in that lets three times the friction pass", process, value("drag_limit", 1.9), "fitting.bad_axes");
    plant("good axes that differ twice as much", process, value("drag_spread", 2.0), "fitting.again");
    plant("an axis cell that is half as fast", axes, every(times("speed", 0.5)), "fitting.pace");
    plant(
        "a list that says the axis cell takes a tenth more",
        "Axis/data/work.csv",
        every(times("takes_h", 1.1)),
        "fitting.count",
    );
    plant(
        "trays that take people twice as long to fill",
        "Axis/inputs/people.csv",
        every(times("expected", 2.0)),
        "fitting.share",
    );
    plant(
        "a list of loads without the trays of the linear units",
        "Axis/data/loads.csv",
        keep(|r| !r["tray"].starts_with("linear unit")),
        "fitting.count",
    );
    plant("a run-in of three hours", process, value("runin_s", 36.0), "fitting.time");
    plant("control and nests at twice the price", more_, every(times("usd", 2.0)), "fitting.parts_price");
    plant(
        "an axis cell with which the crew cannot be smaller",
        "Axis/data/saving.csv",
        every(|r| {
            if r["case"].starts_with("expected") {
                let v = r.f("pay_usd") + 2000.0;
                r.set("pay_usd", format!("{v}"));
            }
        }),
        "fitting.saving",
    );
    plant(
        "the motor of the table of the axis cell is not on the list of own motors",
        "Motors/inputs/replaces.csv",
        keep(|r| &r["bought"] != "axis cell M57"),
        "maker.none_bought",
    );
    all
}

/// Changes one word in the settings of a rail board.
fn word(rail: &'static str, at: usize, value: &'static str) -> Change {
    first(is("rail", rail), move |r| {
        let mut w: Vec<String> = r["words"].split(' ').map(String::from).collect();
        w[at] = value.into();
        r.set("words", w.join(" "));
    })
}

/// Faults of the board R1, electronics/R1.
fn rail_board() -> Vec<Fault> {
    let mut all = vec![];
    let mut plant = |name, table, change, notices| {
        all.push(Fault { name, table, change: Edit::Rows(change), notices });
    };
    const USE: &str = "../electronics/R1/use.csv";
    const SETUP: &str = "../electronics/R1/setup.csv";
    const PARTS: &str = "../electronics/R1/parts.csv";
    const NET: &str = "../electronics/R1/made/netlist.csv";
    let winch = |r: &Row| &r["rail"] == "N17" && r["device"].ends_with("winch") && &r["net"] == "S1A";
    let first_input = |r: &Row| &r["rail"] == "N17" && &r["net"] == "DI1";
    let part = |kind: &'static str, value: &'static str| first(is("kind", kind), set("value", value));
    plant("a winch without a pin on R1", USE, keep(move |r| !winch(r)), "rail_board.placed");
    plant("two wires for one pin", USE, first(first_input, set("pin", "6")), "rail_board.twice");
    plant("a winch on the feed that a stop leaves on", USE, first(winch, set("net", "L1A")), "rail_board.stop_feed");
    plant("an input set to the pin of its neighbour", SETUP, word("N17", 3, "2003"), "rail_board.setup");
    plant("address of another module", SETUP, word("N17", 2, "0205"), "rail_board.setup");
    plant("a winch that nobody watches", SETUP, word("N17", 11, "003E"), "rail_board.watched");
    plant("a valve that lets go when the line is silent", SETUP, word("N17", 41, "0002"), "rail_board.holds");
    plant("ten seconds until a heater goes off", SETUP, word("N17", 1, "6404"), "rail_board.silence_off");
    plant(
        "one second until the outputs go off",
        SETUP,
        every(|r| {
            let words = r["words"].replacen(" 1E", " 0A", 1);
            r.set("words", words);
        }),
        "rail_board.silence_margin",
    );
    plant("all modules on one line", "Control/address.csv", every(set("line", "1")), "rail_board.bus_round");
    plant(
        "sensors that take twice the current",
        "Machines/N20/wires.csv",
        every(times("amps", 2.0)),
        "rail_board.fuse",
    );
    plant(
        "a rail with twice the load",
        "Machines/H-Datum-fixture/wires.csv",
        every(times("amps", 2.0)),
        "rail_board.feed_pin",
    );
    plant("winches of 1.5 A", "Machines/N17/wires.csv", every(times("amps", 1.5)), "rail_board.driver_heat");
    plant(
        "feed track of 0.4 mm",
        "../electronics/R1/made/paths.csv",
        first(is("net", "L24IN"), set("narrowest_mm", "0.4")),
        "rail_board.copper",
    );
    plant(
        "long way to the sensors",
        "../electronics/R1/made/paths.csv",
        first(is("net", "L24A"), times("length_mm", 20.0)),
        "rail_board.voltage_drop",
    );
    plant("boxes of half the size", "Electrical/rails.csv", every(set("box", "60x160x60")), "rail_board.box");
    plant("drivers with a lower limit", PARTS, part("R0R1", "0.2 Ohm 1 %"), "rail_board.drive_reserve");
    plant("coils of 2.2 uH", PARTS, part("IND", "2.2 uH"), "rail_board.coil");
    plant("inputs with 22 kOhm", PARTS, part("R8K06", "22 kOhm 1 %"), "rail_board.input_on");
    plant("inputs with 4.7 kOhm to 0 V", PARTS, part("R1K5", "4.7 kOhm 1 %"), "rail_board.input_off");
    plant("inputs with the old 2.7 kOhm to 0 V", PARTS, part("R1K5", "2.7 kOhm 1 %"), "rail_board.input_leak");
    plant("inputs with 4.7 kOhm in front", PARTS, part("R8K06", "4.7 kOhm 1 %"), "rail_board.lift");
    plant("lamps with 3.3 kOhm", PARTS, part("R8K06", "3.3 kOhm 1 %"), "rail_board.input_heat");
    plant("feedback of the 5 V converter with 3.3 kOhm", PARTS, part("R1K5", "3.3 kOhm 1 %"), "rail_board.five_volts");
    plant(
        "solenoids of 19 W",
        "inputs/links.csv",
        first(
            |r| r["title"].contains("ITS-LS2924B"),
            |r| {
                let title = r["title"].replace("4.5W", "19.2W");
                r.set("title", title);
            },
        ),
        "rail_board.solenoids",
    );
    plant("filter of the inputs too slow", PARTS, part("C100N", "1000 nF"), "rail_board.input_filter");
    plant(
        "clamp diodes that leak 1 uA",
        PARTS,
        first(is("kind", "BAV199"), set("what", "two diodes 75 V, at most 1000 nA at 25 C")),
        "rail_board.analog_drift",
    );
    plant(
        "analog inputs with the old 100 kOhm",
        PARTS,
        part("R47K", "100 kOhm 0.1 % 25 ppm"),
        "rail_board.analog_read",
    );
    plant("shunts of 5 %", PARTS, part("R100R", "100 Ohm 5 %"), "rail_board.current_in");
    plant("output resistors of 5 %", PARTS, part("R100K", "100 kOhm 5 %"), "rail_board.current_out");
    plant("shunts of 390 Ohm", PARTS, part("R100R", "390 Ohm 0.1 %"), "rail_board.output_reach");
    plant(
        "5 V beside 24 V in a plug",
        NET,
        first(|r| &r["ref"] == "J10" && &r["net"] == "L24D", set("pin", "5")),
        "rail_board.beside",
    );
    plant(
        "two sensors change their places in the list of nets",
        NET,
        first(is("ref", "P33"), set("net", "DI2")),
        "rail_board.copper_files",
    );
    plant("a test pad in the wrong place", NET, first(is("ref", "P33"), more("x_mm", 1.27)), "rail_board.field");
    plant(
        "the processor is not on the placing list",
        "../electronics/R1/made/place_M.csv",
        keep(|r| &r["kind"] != "MCU"),
        "rail_board.complete",
    );
    plant("one resistor too few bought", PARTS, first(is("kind", "R0R1"), more("each_M", -1.0)), "rail_board.complete");
    plant(
        "one more change of reels",
        "../electronics/R1/made/place_N.csv",
        first(is("machine", "N08"), set("load", "5")),
        "rail_board.loads",
    );
    plant("a part that melts", PARTS, first(is("kind", "AMP"), set("oven_C", "240")), "rail_board.oven");
    plant(
        "a net in two pieces",
        "../electronics/R1/made/checks.csv",
        first(any, set("failures", "1")),
        "rail_board.layout",
    );
    plant("parts twice as dear", PARTS, every(times("unit_USD", 2.0)), "rail_board.price");
    plant(
        "a sum that nobody added up again",
        "../electronics/R1/savings.csv",
        first(is("name", "r1.all_first_factory_USD"), times("value", 0.9)),
        "rail_board.price_sum",
    );
    all
}

pub struct Caught {
    pub name: &'static str,
    pub notices: &'static str,
    pub before: Finding,
    pub after: Finding,
    pub seconds: f64,
}

impl Caught {
    /// The result fails now. If it failed before too, it has to be worse, by the same rule that stops a push (runner.rs).
    pub fn yes(&self) -> bool {
        let worse = match (self.before.value, self.after.value) {
            (Some(b), Some(a)) => crate::judge::slips(b, a, self.after.lower),
            _ => false,
        };
        self.after.status == Status::Fail && (self.before.status != Status::Fail || worse)
    }

    pub fn line(&self) -> String {
        let v = |f: &Finding| f.value.map_or("no data".into(), g);
        let word = if self.yes() { "caught" } else { "MISSED" };
        format!("{word:8}{:56}{:30}{} -> {}", self.name, self.notices, v(&self.before), v(&self.after))
    }
}

/// Faults in the shape: parts, moves, screws.
fn shapes() -> Vec<Fault> {
    let bend = |f: fn(&mut Value)| -> Edit { Edit::Json(Arc::new(f) as Bend) };
    let rows = Edit::Rows;
    let fault = |name, table, change, notices| Fault { name, table, change, notices };
    vec![
        fault(
            "a post stands 40 mm nearer to a jaw",
            "data/source.json",
            bend(|v| more_json(&mut part(v, "A-Datum-press", |p| p["name"] == "Post-1")["centre"][0], 40.0)),
            "sweep",
        ),
        fault(
            "an arm goes 40 mm too far",
            "study/motion/A-Datum-press.json",
            bend(|v| {
                let jobs = v["traces"].as_object_mut().unwrap().values_mut();
                let steps = jobs.flat_map(|t| t.as_array_mut().unwrap());
                let moves = steps.filter_map(|s| s.get_mut("move")?.get_mut("draw"));
                let far = |p: &&mut Value| p[1].as_f64();
                let last = moves.min_by(|a, b| far(a).partial_cmp(&far(b)).unwrap()).expect("an arm");
                more_json(&mut last[1], -40.0);
            }),
            "sweep",
        ),
        fault(
            "nobody says why a drill touches the work",
            "inputs/contacts.csv",
            rows(keep(|r| &r["machine"] != "H-Mill-drill")),
            "sweep",
        ),
        fault(
            "a motor sits 25 mm from its place",
            "data/stages.json",
            bend(|v| {
                let solids = v.as_array_mut().unwrap().iter_mut().flat_map(|r| r["_solids"].as_array_mut().unwrap());
                let motor = solids.into_iter().find(|s| s["role"] == "motor").expect("a motor");
                for side in ["lo", "hi"] {
                    (0..3).for_each(|i| more_json(&mut motor[side][i], 25.0));
                }
            }),
            "stages",
        ),
        fault(
            "a bracket is 25 mm too long",
            "Stages/shapes.json",
            bend(|v| {
                let bracket = v.as_object_mut().unwrap().values_mut().next().unwrap();
                (3..6).for_each(|i| more_json(&mut bracket["add"][0][i], 25.0));
            }),
            "stages",
        ),
        fault(
            "a screw two sizes too short",
            "Machines/N07/joints.csv",
            rows(every(|r| {
                if let Some((m, l)) = r["screw"].split_once('x') {
                    let shorter = format!("{m}x{}", g(num(l) - 6.0));
                    r.set("screw", shorter);
                }
            })),
            "grip",
        ),
        fault("threads only 2 mm deep", "Machines/N08/holes.csv", rows(every(set("depth", "2"))), "grip"),
        fault(
            "a slide is screwed tight",
            "Machines/N07/joints.csv",
            rows(every(|r| {
                if &r["type"] == "plain slide" {
                    r.set("type", "screw");
                }
            })),
            "jointmove",
        ),
        fault("the list of the drives has lost its loads", "data/axes.csv", rows(every(set("items", ""))), "jointmove"),
        fault(
            "the glued joints are not on the list",
            "Stages/glued.csv",
            rows(keep(|r| &r["machine"] != "N08")),
            "held",
        ),
        fault("nobody drew the screws of the brackets", "Stages/fixings.csv", rows(Arc::new(|t| t.clear())), "held"),
        fault(
            "a rail sits in a printed holder",
            "Holders/holders.csv",
            rows(first(any, set("part_number", "MGN12H"))),
            "bolts",
        ),
        fault(
            "holes for small slides three times too wide",
            "Machines/N07/holes.csv",
            rows(every(times("dia", 3.0))),
            "bolts",
        ),
        fault(
            "nobody chose how to hold the bought parts",
            "Parts/choice.csv",
            rows(every(set("how", "bolted"))),
            "bolts",
        ),
        fault(
            "the build list upside down",
            "Machines/N15/brackets.csv",
            rows(Arc::new(|t| t.reverse())),
            "build_order",
        ),
        fault(
            "a joint is lost from the build list",
            "Machines/S-Utility-witness/brackets.csv",
            rows(keep(|r| &r["onto"] != "Bridge")),
            "build_order",
        ),
        fault(
            "nobody says when a drive goes together",
            "Machines/N18/brackets.csv",
            rows(keep(|r| &r["do"] != "put the drive together")),
            "build_order",
        ),
        fault(
            "the build list wants a screwdriver everywhere",
            "Machines/H-Turning/brackets.csv",
            rows(every(set("tool", "screwdriver"))),
            "build_order",
        ),
        fault(
            "holes for drives that are gone",
            "Machines/L-Issue-rack/joints.csv",
            rows(every(set("replaced", "yes"))),
            "build_order",
        ),
    ]
}

fn more_json(v: &mut Value, by: f64) {
    *v = json!(v.as_f64().expect("a number") + by);
}

/// The first drawn part of a machine that fits.
fn part<'a>(v: &'a mut Value, machine: &str, fits: impl Fn(&Value) -> bool) -> &'a mut Value {
    let parts = v[machine]["parts"].as_array_mut().expect("a machine");
    parts.iter_mut().find(|p| fits(p)).expect("no part fits, the fault cannot be planted")
}

/// Plants every fault by itself and asks the models of that area again.
/// All of them, or the share that FAULT_SHARE names: 2/3 is the second of three. GitHub runs the shares side by side.
pub fn run(d: &Design) -> Vec<Caught> {
    let share = std::env::var("FAULT_SHARE").ok().map(|s| {
        let (k, n) = s.split_once('/').expect("FAULT_SHARE is like 2/3");
        (k.parse::<usize>().expect("a number"), n.parse::<usize>().expect("a number"))
    });
    let areas = areas(share);
    if !areas.is_empty() {
        println!("  areas: {}", areas.join(" "));
    }
    let got = run_some(d, &areas);
    let mut slow: Vec<&Caught> = got.iter().collect();
    slow.sort_by(|a, b| b.seconds.total_cmp(&a.seconds));
    slow.iter().take(12).for_each(|c| println!("  {:.0} s  {}: {}", c.seconds, c.notices, c.name));
    got.iter().filter(|c| !c.yes()).for_each(|c| println!("  {}", c.line()));
    got
}

/// The areas of one share, so that no model runs in two of them. Without a share: none, which means all.
fn areas(share: Option<(usize, usize)>) -> Vec<String> {
    let Some((k, n)) = share else { return vec![] };
    let mut count: BTreeMap<String, usize> = BTreeMap::new();
    for f in list().iter().chain(&shapes()) {
        *count.entry(models::area_name(f.notices).into()).or_default() += 1;
    }
    let mut big: Vec<(String, usize)> = count.into_iter().collect();
    big.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
    // each area goes to the share that has the fewest faults so far
    let mut parts: Vec<(usize, Vec<String>)> = vec![(0, vec![]); n];
    for (area, faults) in big {
        let i = (0..n).min_by_key(|i| parts[*i].0).expect("at least one share");
        parts[i].0 += faults;
        parts[i].1.push(area);
    }
    parts.swap_remove(k - 1).1
}

/// Only the faults that results of these areas have to notice. No area: all.
pub fn run_some(d: &Design, areas: &[String]) -> Vec<Caught> {
    let mut sound: BTreeMap<String, Finding> = models::run(d, areas).into_iter().map(|f| (f.id.clone(), f)).collect();
    let shapes_too = geometry::ALL.iter().filter(|c| areas.is_empty() || areas.iter().any(|a| a == c.id));
    sound.extend(shapes_too.map(|c| (c.id.into(), c.finding(&(c.run)(d)))));
    let mut all = list();
    all.extend(shapes());
    all.retain(|f| areas.is_empty() || areas.iter().any(|a| models::area_name(f.notices) == a));
    let next = std::sync::atomic::AtomicUsize::new(0);
    let (doing, over) = (Mutex::new(BTreeMap::new()), std::sync::atomic::AtomicBool::new(false));
    let one = |i: usize, f: &Fault| {
        let clock = std::time::Instant::now();
        doing.lock().unwrap().insert(i, clock);
        let bad = d.with(f.table, f.change.clone()).only(f.notices);
        let after = match geometry::find(f.notices) {
            Some(c) => c.finding(&(c.run)(&bad)),
            None => models::area_of(f.notices)(&bad)
                .into_iter()
                .find(|r| r.id == f.notices)
                .expect("a result with that name"),
        };
        let seconds = clock.elapsed().as_secs_f64();
        doing.lock().unwrap().remove(&i);
        if seconds > 60.0 {
            println!("  {seconds:.0} s  {}: {}", f.notices, f.name);
        }
        let before = sound.get(f.notices).unwrap_or_else(|| panic!("no result {}", f.notices)).clone();
        Caught { name: f.name, notices: f.notices, before, after, seconds }
    };
    let workers = std::thread::available_parallelism().map_or(2, |n| n.get().min(8));
    let mut got: Vec<(usize, Caught)> = std::thread::scope(|s| {
        let work = || {
            let mut mine = vec![];
            loop {
                let i = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                let Some(f) = all.get(i) else { return mine };
                mine.push((i, one(i, f)));
            }
        };
        // a job that is cut off would not say which fault it waited for
        s.spawn(|| {
            for second in 1.. {
                std::thread::sleep(std::time::Duration::from_secs(1));
                if over.load(std::sync::atomic::Ordering::Relaxed) {
                    break;
                }
                if second % 120 == 0 {
                    let started = next.load(std::sync::atomic::Ordering::Relaxed).min(all.len());
                    println!("  after {second} s: {started} of {} begun", all.len());
                    for (i, clock) in doing.lock().unwrap().iter().filter(|(_, c)| c.elapsed().as_secs() > 60) {
                        println!("    {} s so far  {}: {}", clock.elapsed().as_secs(), all[*i].notices, all[*i].name);
                    }
                }
            }
        });
        let running: Vec<_> = (0..workers).map(|_| s.spawn(work)).collect();
        // a worker that broke down must not leave the one above waiting, so its error comes after the word that all is over
        let done: Vec<_> = running.into_iter().map(|t| t.join()).collect();
        over.store(true, std::sync::atomic::Ordering::Relaxed);
        done.into_iter().flat_map(|t| t.unwrap()).collect()
    });
    got.sort_by_key(|x| x.0);
    got.into_iter().map(|x| x.1).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_fault_is_in_one_share() {
        let all: Vec<String> = (1..=4).flat_map(|k| areas(Some((k, 4)))).collect();
        for f in list().iter().chain(&shapes()) {
            let area = models::area_name(f.notices);
            assert_eq!(all.iter().filter(|a| *a == area).count(), 1, "{area}");
        }
    }

    #[test]
    fn a_fault_counts_only_if_its_result_gets_worse() {
        let see = |before: Option<f64>, after: Option<f64>| {
            let f = |v| crate::judge::most("a.b", "", v, "", 1.0);
            Caught { name: "", notices: "a.b", before: f(before), after: f(after), seconds: 0.0 }.yes()
        };
        assert!(see(Some(0.5), Some(2.0)));
        assert!(see(Some(2.0), Some(3.0)));
        assert!(!see(Some(2.0), Some(2.0)));
        assert!(!see(Some(2.0), Some(1.5)));
        assert!(!see(Some(0.5), Some(0.9)));
        assert!(!see(Some(0.5), None));
        assert!(!see(Some(2.0), None));
    }

    /// Each planted fault names a result. The model that is asked again must be the one that gives it.
    #[test]
    fn every_fault_finds_its_result() {
        let d = Design::here();
        let has: std::collections::BTreeSet<String> = models::ALL
            .iter()
            .flat_map(|(_, f)| {
                f(&d).into_iter().filter(|r| std::ptr::fn_addr_eq(models::area_of(&r.id), *f)).map(|r| r.id)
            })
            .collect();
        let lost: Vec<_> =
            list().iter().map(|f| f.notices).filter(|n| geometry::find(n).is_none() && !has.contains(*n)).collect();
        assert!(lost.is_empty(), "{lost:?}");
    }

    /// The faults planted for the board D4. The program itself plants all of them, this takes only its own.
    #[test]
    fn faults_of_the_step_drive_are_noticed() {
        let d = Design::here();
        let all: Vec<Fault> = list().into_iter().filter(|f| f.notices.starts_with("step_")).collect();
        assert!(all.len() > 8);
        for f in all {
            let bad = d.with(f.table, f.change.clone()).only(f.notices);
            let area = models::area_of(f.notices);
            let get = |d: &Design| area(d).into_iter().find(|r| r.id == f.notices).expect("a result with that name");
            assert_ne!(
                get(&Design::here().only(f.notices)).status,
                Status::Fail,
                "{} fails without a fault",
                f.notices
            );
            assert_eq!(get(&bad).status, Status::Fail, "nobody notices: {}", f.name);
        }
    }
}
