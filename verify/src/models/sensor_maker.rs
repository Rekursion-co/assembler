//! Sensor maker N22: is its sled known well enough, is its press strong and stiff enough, does the nest hold a sensor, and do all sensors of a line get ready in time?

use std::collections::BTreeMap;
use std::f64::consts::PI;

use super::finisher;
use super::motion::G;
use crate::judge::{Finding, Worst, least, most, none};
use crate::table::{Design, Row, Rows, array, numbers};

const AT: &str = "Modules/N22/";
const ALUMINIUM: f64 = 69_000.0; // N/mm2
const BRASS: f64 = 0.15; // friction of a greased steel screw in a brass nut
const DRY: f64 = 0.20; // steel screw in a nut of POM, on the safe side
const RAIL_C0: f64 = 5880.0; // N, MGN12H, design/Parts/drives_b.csv
const RAIL_MP: f64 = 36_260.0; // Nmm, the same page
const BEARING: f64 = 3000.0; // N at rest, F8-16M: the lowest of four shop pages
const CELL_MOST: f64 = 1.2; // times its range, page of the maker

fn rows(d: &Design, name: &str) -> Rows {
    d.rows(&format!("{AT}{name}.csv"))
}

/// One line of a table by its name.
fn pick(d: &Design, table: &str, key: &str, name: &str) -> Row {
    let t = rows(d, table);
    t.iter().find(|r| &r[key] == name).unwrap_or_else(|| panic!("no {name} in {table}.csv")).clone()
}

fn geo(d: &Design, name: &str) -> f64 {
    pick(d, "geometry", "name", name).f("value")
}

fn middle(r: &Row, axis: &str) -> f64 {
    (r.f(&format!("{axis}0")) + r.f(&format!("{axis}1"))) / 2.0
}

fn size(r: &Row, axis: &str) -> f64 {
    r.f(&format!("{axis}1")) - r.f(&format!("{axis}0"))
}

/// Torque at a trapezoidal screw, Roloff/Matek: T = F·d2/2·tan(angle of the lead + angle of friction). The flank leans by 15 degrees.
fn screw_torque(force: f64, across: f64, pitch: f64, lead: f64, rub: f64) -> f64 {
    let d2 = across - pitch / 2.0;
    let rho = (rub / (15f64).to_radians().cos()).atan();
    force * d2 / 2.0 * ((lead / (PI * d2)).atan() + rho).tan() / 1000.0
}

/// Seconds that a distance sensor gets warm: until it rises by less than 0.1 °C in 20 s, electronics/T1/README.md.
const WARM: f64 = 120.0;

/// The errors of the references, for each kind of sensor. A reference has to be four times better than what it judges.
fn references(d: &Design) -> Vec<Finding> {
    let boxes = |n: &str| pick(d, "boxes", "part", n);
    let (scale, white) = (boxes("scale"), boxes("white"));
    // the sensor looks at the middle of the target. The scale lies lower and beside it, so every tilt of the sled counts with these arms
    let arms = [middle(&white, "z") - middle(&scale, "z"), middle(&scale, "x") - middle(&white, "x")];
    let list = rows(d, "accuracy");
    let sum = |of: &str, full: f64| -> f64 {
        let e = |r: &Row| match &r["unit"] {
            "urad" => r.f("value") * arms[usize::from(r["name"].contains("turns"))] / 1000.0, // um
            "% of the force" => r.f("value") / 100.0 * full,
            _ => r.f("value") * r.f("um_per_unit"),
        };
        list.iter().filter(|r| &r["for"] == of).map(|r| e(r).powi(2)).sum::<f64>().sqrt()
    };
    let mut out = vec![];
    for (how, unit, per) in [("distance", "mm", 1000.0), ("force", "N", 1.0), ("metal", "mm", 1000.0)] {
        let mut worst = Worst::most();
        for r in rows(d, "recipes").iter().filter(|r| &r["how"] == how) {
            let of = if how == "force" { &r["tip"] } else { how };
            worst.see(sum(of, r.f("to")) / per / r.f("good"), &r["sensor"]);
        }
        out.push(
            most(
                &format!("sensor_maker.{how}_reference"),
                &format!("Error of the reference for {how} over the error that a sensor may have"),
                worst.value(),
                "",
                0.25,
            )
            .worst(worst.at)
            .basis(format!("root of the sum of squares of accuracy.csv in {unit}. ISO 10012: about four times better than what it judges")),
        );
    }
    out
}

/// Torque of both motors: the sled at speed and where the cam opens the lever, the press at its full force.
fn torque(d: &Design) -> Finding {
    let mut worst = Worst::least();
    let (sled, press) = (pick(d, "axes", "axis", "sled"), pick(d, "axes", "axis", "press"));
    let turn = |r: &Row| {
        let a = r.f("accel_mm_s2") / 1000.0;
        r.f("rotor_kgm2") * a * 2.0 * PI * r.f("gear") / (r.f("lead_mm") / 1000.0)
    };
    // at speed: the seals, the lip of the scale, the wires and the mass. Half of the torque at rest is left
    let drag = 12.0 + 0.02 * sled.f("moved_kg") * G;
    let run =
        screw_torque(drag + sled.f("moved_kg") * sled.f("accel_mm_s2") / 1000.0, 8.0, 2.0, sled.f("lead_mm"), DRY)
            + turn(&sled);
    worst.see(0.5 * sled.f("holding_Nm") / run, "sled at speed");
    // the cam stands at the end of the way, where the sled is slow
    worst.see(
        0.8 * sled.f("holding_Nm") / screw_torque(drag + cam(d), 8.0, 2.0, sled.f("lead_mm"), DRY),
        "sled at the cam",
    );
    // half of the current that the motor stands, 1.0 of 2.0 A. The collar runs on balls
    let need = screw_torque(press.f("push_N"), 8.0, 2.0, press.f("lead_mm"), BRASS);
    worst.see(0.5 * press.f("holding_Nm") * press.f("gear") * 0.9 / need, "press at full force");
    least("sensor_maker.torque", "Torque of the motors over what they need", worst.value(), "x", 1.25)
        .worst(worst.at)
        .basis("T = F·d2/2·tan(lead + friction), 0.15 for greased brass, 0.20 for POM. Standing still or slow, so 1.25 is enough")
        .note("A sled that loses steps is noticed at every point: the scale has to agree with the motor within 0.15 mm.")
}

/// Force along the way while the cam opens the lever. The spring from its name.
fn cam(d: &Design) -> f64 {
    let (moment, _) = spring(d);
    let (push, slope) = (moment / (geo(d, "crank") * 0.8), geo(d, "cam_in") / geo(d, "cam_long")); // the pin stands up to 37 degrees off
    push * (slope + 0.15) / (1.0 - 0.15 * slope)
}

/// Moment of the lever spring when the lever is closed, and the stress in its wire. DIN EN 13906-3.
fn spring(d: &Design) -> (f64, f64) {
    let t = rows(d, "purchased");
    let name = t.iter().find(|r| r["name"].starts_with("torsion spring")).expect("the spring")["name"].to_string();
    let v: Vec<f64> = numbers(&name, &[' ', ',']).into_iter().filter(|v| *v > 0.0).collect();
    let (wire, mean, turns) = (v[0], v[1], v[2]);
    let turned = 160f64.to_radians();
    let moment = 206_000.0 * wire.powi(4) / (64.0 * mean * turns) * turned;
    let w = mean / wire;
    let bent = (4.0 * w * w - w - 1.0) / (4.0 * w * (w - 1.0));
    (moment, bent * 32.0 * moment / (PI * wire.powi(3)))
}

fn lever(d: &Design) -> Vec<Finding> {
    let (moment, stress) = spring(d);
    let force = moment / geo(d, "finger");
    let pins = 5.0 * 0.65;
    vec![
        least("sensor_maker.hold", "Force of the lever over the push of the five contacts", force / pins, "x", 1.4)
            .worst(format!("{force:.1} N against {pins:.2} N"))
            .basis(
                "M = E·d⁴·angle/(64·D·n) over the length of the finger, 0.65 N for each contact at its working point",
            ),
        most("sensor_maker.spring", "Stress in the wire of the lever spring", stress, "N/mm2", 1330.0).basis(
            "EN 13906-3 with the factor for the inner side. Limit 0.7 of 1,900 N/mm2 for wire of 1.4 mm, EN 10270-1 SM",
        ),
    ]
}

/// The way of the force: nut, screw, bearing, plates, columns, rail. Each part by itself at 981 N.
fn press(d: &Design) -> Vec<Finding> {
    let f = pick(d, "axes", "axis", "press").f("push_N");
    let boxes = |n: &str| pick(d, "boxes", "part", n);
    let (nut, top, west, east, low, side, post) = (
        boxes("press_nut"),
        boxes("top_plate"),
        boxes("column_west"),
        boxes("column_east"),
        boxes("cross_low"),
        boxes("cross_side"),
        boxes("cross_post"),
    );
    let mut worst = Worst::least();
    let turns = size(&nut, "z") / 2.0;
    worst.see(10.0 / (f / (PI * 7.0 * 1.0 * turns)), "pressure in the brass nut, 10 N/mm2");
    worst.see(BEARING / f, "thrust bearing");
    worst.see(200.0 / (f / (2.0 * PI * 1.5f64.powi(2))), "pin of the collar, hardened, 200 N/mm2 in shear");
    let left = PI / 4.0 * 5.5f64.powi(2) - 3.0 * 5.5;
    worst.see(300.0 / (f / left), "screw beside the hole for that pin, 300 N/mm2");
    let long = size(&boxes("press_screw"), "z");
    let core = PI * 5.5f64.powi(4) / 64.0;
    worst.see(PI * PI * 206_000.0 * core / (long * long) / f / 2.5, "screw buckles, 2.5 times");
    // plates as beams between their supports, a load in the middle, less the hole in the middle
    let span = middle(&east, "x") - middle(&west, "x");
    let bend = |f: f64, l: f64, wide: f64, high: f64| {
        (f * l / 4.0 / (wide * high * high / 6.0), f * l.powi(3) / (48.0 * ALUMINIUM * wide * high.powi(3) / 12.0))
    };
    let up = bend(f, span, size(&top, "y") - 16.0, size(&top, "z"));
    let deck = bend(f, span, size(&west, "y"), size(&boxes("deck"), "z"));
    let cross = bend(f, middle(&post, "x") - middle(&side, "x"), size(&side, "y"), size(&low, "z"));
    for (n, s) in [("top plate", up.0), ("deck", deck.0), ("crosshead", cross.0)] {
        worst.see(110.0 / s, format!("{n} bends, 110 N/mm2"));
    }
    // the farthest place where the press comes down, away from the middle of the carriage of the sled
    let arm =
        rows(d, "recipes").iter().filter(|r| !r["spot_mm"].is_empty()).map(|r| r.f("spot_mm")).fold(0.0, f64::max);
    worst.see(1.0 / (f / RAIL_C0 + f * arm / RAIL_MP), "carriage of the sled at rest");
    // everything that gives way between tip and motor, with the plastic nest below the steel disc
    let nest = boxes("nest");
    let stands = pick(d, "boxes", "part", "anvil");
    let plastic = f / (PI / 4.0 * size(&stands, "x").powi(2)) / 2000.0 * (stands.f("z0") - nest.f("z0"));
    let give = up.1 + deck.1 + cross.1 + plastic;
    let start = 0.6 + 0.4; // the program counts from 0.6 mm above the button and gives up 1 mm below it
    vec![
        least("sensor_maker.press", "Strength of the press over 981 N, its weakest part", worst.value(), "x", 1.5)
            .worst(worst.at)
            .basis("Roloff/Matek: pressure in the thread, Euler, beams on two supports. Rail and bearing by their load at rest"),
        most("sensor_maker.press_gives", "The press gives way at full force", give, "mm", start)
            .worst(format!("nest {plastic:.3}, plates {:.3}", up.1 + deck.1 + cross.1))
            .basis("beams on two supports and a plastic column of E = 2,000 N/mm2. The load cell bends as well, its page does not say how much")
            .note("It costs way and no accuracy: the cell measures the force itself."),
    ]
}

/// What a press that runs on by mistake does to the load cell. The program may never let it come to that.
fn overload(d: &Design) -> Finding {
    let steps = 6.0; // 1/mm, STIFF in Control/calibrator.py: full force on a sixth of a millimetre
    let mut worst = Worst::most();
    for r in rows(d, "recipes").iter().filter(|r| &r["how"] == "force") {
        let range = geo(d, &format!("{}_most_N", &r["tip"]));
        let most = (1.1 * r.f("to")).min(range);
        // the longest step begins just above the last force that was read
        let after = 1.1 * most; // where the program aims when the sensor is as stiff as it assumes
        let first = 0.2 * steps * r.f("to"); // the last step of 0.2 mm before the button can hit a sensor that lies too high
        worst.see(after.max(first) / (CELL_MOST * range), &r["sensor"]);
    }
    most("sensor_maker.overload", "Highest force after one step of the press over what the cell stands", worst.value(), "x", 1.0)
        .worst(worst.at)
        .basis("steps of Control/calibrator.py against 1.2 times the range, pages of the maker")
        .note("Only the program protects the cells. The motor could push harder than 1,177 N, and a stop leaves the force where it is: turn the coupling back by hand.")
}

/// Every place that a list asks for lies on the ways of both axes, and target and tips clear the sensor.
fn places(d: &Design) -> Finding {
    let home: BTreeMap<String, Row> = rows(d, "home").iter().map(|r| (r["axis"].to_string(), r.clone())).collect();
    let (sled, press) = (&home["N22/Y1"], &home["N22/Z2"]);
    let mut wrong = vec![];
    let mut fits = |who: &str, what: &str, v: f64, h: &Row| {
        if v < h.f("limit_low") || v > h.f("limit_high") {
            wrong.push(format!("{who}: {what} at {v:.1}"));
        }
    };
    for r in rows(d, "recipes").iter() {
        let s = &r["sensor"];
        match &r["how"] {
            "distance" => {
                for k in ["from", "to"] {
                    fits(s, "sled", geo(d, "white_y") - geo(d, "load_y") - r.f("front_mm") - r.f(k), sled);
                }
            }
            "force" | "metal" => {
                let tip = &r["tip"];
                fits(s, "sled", geo(d, &format!("{tip}_y")) - r.f("spot_mm") - geo(d, "load_y"), sled);
                let touch = geo(d, &format!("{tip}_z")) - geo(d, "plane_z") - r.f("high_mm");
                let (first, last) =
                    if &r["how"] == "force" { (touch - 3.0, touch + 1.0) } else { (touch - 22.0, touch) };
                fits(s, "press begins", first, press);
                fits(s, "press ends", last, press);
            }
            "card" => {
                fits(s, "sled", geo(d, "card_y") - geo(d, "load_y"), sled);
                for far in ["high_mm", "far_mm"] {
                    fits(s, "press", geo(d, "card_z") - geo(d, "plane_z") - r.f("nozzle_z_mm") - r.f(far), press);
                }
            }
            how => {
                let at = if how == "beam" { "lamp_y" } else { "eye_y" };
                fits(s, "sled", geo(d, at) - geo(d, "load_y"), sled);
                fits(s, "press", geo(d, "ref_z") - geo(d, "plane_z") - r.f("high_mm") - LOOK, press);
            }
        }
    }
    none("sensor_maker.places", "Places of the job lists that the axes do not reach", "places", &wrong, 4)
        .basis("recipes.csv and geometry.csv against home.csv")
}

/// Do recipes.csv and tray.csv say the same as nest.csv, which each sensor brings along? And does the sensor fit where the rules allow it?
fn nests(d: &Design) -> Finding {
    let mut wrong = vec![];
    for r in rows(d, "recipes").iter() {
        let (kind, sensor) = (&r["kind"], &r["sensor"]);
        let Some(t) = d.rows_if(&format!("../electronics/{kind}/nest.csv")) else {
            wrong.push(format!("{kind} has no nest.csv"));
            continue;
        };
        let mine = |what: &str| {
            t.iter()
                .find(|n| &n["what"] == what && n["variant"] == r["nest"])
                .map(|n| [n.f("x_mm"), n.f("y_mm"), n.f("z_mm")])
        };
        // the bought load buttons run on 5 V and so do ours. Everything else hangs on the 24 V of the line
        if r.f("supply_V") != if kind == "F1" { 5.0 } else { 24.0 } {
            wrong.push(format!("{sensor} gets {} V", &r["supply_V"]));
        }
        let mut same = |what: &str, a: f64, b: f64, room: f64| {
            if (a - b).abs() > room {
                wrong.push(format!("{sensor}: {what} {a} here, {b} in nest.csv"));
            }
        };
        if let Some(n) = mine("nozzle") {
            for (k, b) in ["nozzle_x_mm", "nozzle_y_mm", "nozzle_z_mm"].iter().zip(n) {
                same(k, r.f(k), b, 0.05);
            }
        } else {
            same("nozzle", 1.0, 0.0, 0.0);
        }
        if let (false, Some(n)) = (r["spot_mm"].is_empty(), mine("middle")) {
            same("spot", r.f("spot_mm"), n[1], 0.05);
            same("height", r.f("high_mm"), n[2], 0.05);
        }
        let Some((lo, hi)) = mine("corner_low").zip(mine("corner_high")) else {
            wrong.push(format!("{sensor} has no corners"));
            continue;
        };
        if lo[0] < -23.0 || hi[0] > 23.0 || lo[1] < -25.0 || hi[1] > 25.0 || lo[2] < -0.5 || hi[2] > 21.0 {
            wrong.push(format!("{sensor} is larger than the nest allows"));
        }
        // neighbours in the tray keep 2 mm for the wall between them, and the tray ends where the plate of N21 ends
        for t in rows(d, "tray").iter().filter(|t| &t["sensor"] == sensor) {
            for (k, n, p) in [(0, "columns", "pitch_x"), (1, "rows", "pitch_y")] {
                if t.f(n) > 1.0 && t.f(p) < hi[k] - lo[k] + 2.0 {
                    wrong.push(format!("{sensor}: pockets {} mm apart for {:.1} mm", &t[p], hi[k] - lo[k]));
                }
            }
            let end = [
                t.f("x") + (t.f("columns") - 1.0) * t.f("pitch_x") + hi[0],
                t.f("y") + (t.f("rows") - 1.0) * t.f("pitch_y") + hi[1],
            ];
            if t.f("x") + lo[0] < 120.0 || end[0] > 260.0 || t.f("y") + lo[1] < 80.0 || end[1] > 190.0 {
                wrong.push(format!("{sensor}: the tray stands over the edge of the pocket plate"));
            }
        }
    }
    none(
        "sensor_maker.nests",
        "Differences between the lists of N22 and the drawings of the sensors",
        "faults",
        &wrong,
        4,
    )
    .basis("recipes.csv and tray.csv against electronics/*/nest.csv. Pocket plate of N21: x 120 to 260, y 80 to 190")
}

/// Distance between a light gate in the nest and the one above it.
const LOOK: f64 = 100.0;

/// Do the light gates in the nest look straight into those below the crosshead? These hang upside down with their light to the west, so that their south is north.
fn light(d: &Design) -> Finding {
    let nest = d.rows("../electronics/G1/nest.csv");
    let beam = |v: &str| {
        let r = nest.iter().find(|r| &r["variant"] == v && &r["what"] == "beam").expect("a beam");
        [r.f("x_mm"), r.f("y_mm")]
    };
    let mut worst = Worst::most();
    let load = pick(d, "places", "place", "load");
    for (what, at, below, above) in [("lamp above", "lamp_y", "R", "S"), ("eye above", "eye_y", "S", "R")] {
        let (up, low) = (pick(d, "places", "place", what), beam(below));
        let x = up.f("x") - load.f("x") - low[0];
        let y = up.f("y") - beam(above)[1] - geo(d, at) - low[1];
        worst.see((x.hypot(y) / LOOK).atan().to_degrees(), what);
    }
    most(
        "sensor_maker.light",
        "Angle by which a light gate looks past the one above the nest",
        worst.value(),
        "degree",
        2.0,
    )
    .worst(worst.at)
    .basis("places.csv and geometry.csv against electronics/G1/nest.csv. 2 degrees of 12 to the half light cost 2 %")
}

/// Home switches that are pushed straight on: Omron SS-01GL.
fn home(d: &Design) -> Finding {
    let (click, spread, over) = (8.8 + 2.9, 0.8, 1.2); // OP and OT, the holes stand 2.9 mm above the back
    let mut wrong = vec![];
    for r in rows(d, "home").iter() {
        let deep = click - r.f("pushed_from_back");
        if (deep - r.f("edge_mm").abs()).abs() > 0.05 {
            wrong.push(format!("{}: clicks {deep:.1} mm before rest, the list says {}", &r["axis"], &r["edge_mm"]));
        }
        if deep > over {
            wrong.push(format!("{}: pushed {deep:.1} mm beyond the click", &r["axis"]));
        }
        if deep <= 0.0 || deep + spread < 0.0 {
            wrong.push(format!("{}: never clicks", &r["axis"]));
        }
    }
    none("sensor_maker.home_switch", "Home switches that do not click where they should", "faults", &wrong, 3)
        .basis("Omron data sheet SS: OP 8.8 +-0.8, OT 1.2 mm. The holes are marked from the switch, which takes the tolerance away")
}

/// Every wire against the lists of nets of both boards, and nothing that a sensor, a cell, a motor or the lid needs is left out.
fn wiring(d: &Design) -> Finding {
    let list = rows(d, "wires");
    let mut wrong = vec![];
    let mut used = BTreeMap::new();
    for r in list.iter() {
        let net = d.rows(&format!("../electronics/{}/made/netlist.csv", &r["board"]));
        let is =
            net.iter().find(|n| n["part"] == r["socket"] && n["pin"] == r["pin"]).map_or("not there", |n| &n["net"]);
        if is != &r["net"] {
            wrong.push(format!("{} {} pin {} is {is}, not {}", &r["board"], &r["socket"], &r["pin"], &r["net"]));
        }
        let twice = used.insert((r["board"].to_string(), r["socket"].to_string(), r["pin"].to_string()), ()).is_some();
        if twice && !r["basis"].contains("twin ferrule") {
            wrong.push(format!("{} {} pin {} has two wires", &r["board"], &r["socket"], &r["pin"]));
        }
    }
    // device, its end, the net that it needs
    let need = [
        ("nest", "contact 1", "NEST"),
        ("nest", "contact 2", "NGND"),
        ("nest", "contact 3", "SIG"),
        ("nest", "contact 4", "CAL"),
        ("nest", "contact 5", "LOOP"),
        ("glass scale", "A", "SA"),
        ("glass scale", "B", "SB"),
        ("glass scale", "5 V", "5VS"),
        ("cell of 981 N", "green", "S1P"),
        ("cell of 981 N", "white", "S1N"),
        ("cell of 981 N", "red", "A33"),
        ("cell of 49 N", "green", "S2P"),
        ("cell of 49 N", "white", "S2N"),
        ("cell of 49 N", "red", "A33"),
        ("relay 1 of the lid", "contact 13-14", "X1"),
        ("relay 2 of the lid", "contact 13-14", "X2"),
        ("lamp above", "24 V", "O1"),
        ("eye above", "output", "LOOP"),
        ("motor N22/Y1", "A+", "PH1AP"),
        ("motor N22/Z2", "A+", "PH2AP"),
        ("home switch N22/Y1", "closed when pressed", "HM1"),
        ("encoder and home switch of N22/Z2", "home switch, closed when pressed", "HM2"),
        ("encoder and home switch of N22/Z2", "A+", "Q2AP"),
        ("encoder and home switch of N22/Z2", "B+", "Q2BP"),
        ("plug P1: 48 V", "48 V", "48IN"),
        ("plug P1: 24 V", "24 V", "24VE"),
        ("plug P1: 24 V", "24 V", "L24IN"),
    ];
    for (what, end, net) in need {
        if !list.iter().any(|r| &r["device"] == what && &r["device_end"] == end && &r["net"] == net) {
            wrong.push(format!("{what}: {end} is not on {net}"));
        }
    }
    none("sensor_maker.wiring", "Faults between wires, card and step drive", "faults", &wrong, 4).basis(
        "wires.csv against electronics/C1 and D4/made/netlist.csv. Colours of the cells from the pages of their maker",
    )
}

/// Time for all sensors of one line, from the steps of the program and the moves of N21. A person changes inserts.
fn hours(d: &Design) -> Finding {
    let plan = d.json(&format!("{AT}plan.json"));
    let lists = &plan["inside"]["N21"]["moves"];
    let v = |axis: &str, k: &str| pick(d, "axes", "axis", axis).f(k);
    let go = |axis: &str, way: f64| {
        (1.875 * way / v(axis, "speed_mm_s")).max((5.78 * way / v(axis, "accel_mm_s2")).sqrt()).max(0.05) + 0.15
    };
    let mut total = 0.0;
    let mut parts = vec![];
    for r in rows(d, "recipes").iter() {
        let n = numbers(&r["points"], &[' ']);
        let read = r.f("time_ms") / 1000.0 + 0.15;
        let mut s = 0.45 + 0.1 + 2.0; // power, who, storing
        match &r["how"] {
            "distance" => {
                let far = r.f("to") + r.f("front_mm");
                let (points, spots) = (n[0], r.f("spots"));
                // the smallest way takes 0.05 s, then 0.04 s of rest for a point and 0.08 s for a check. Job and four registers: 0.06 s
                s += WARM
                    + 2.0 * go("sled", far)
                    + (points + 5.0) * go("sled", (r.f("to") - r.f("from")) / 5.0)
                    + points * spots * 0.15
                    + 5.0 * spots * 0.19;
            }
            "force" => {
                let down = geo(d, "force_50_z") - geo(d, "plane_z") - r.f("high_mm");
                s += 2.0 * go("sled", 180.0)
                    + 2.0 * go("press", down)
                    + (12.0 + 30.0) * (go("press", 0.05) + read)
                    + (n[0] + 5.0) * (3.0 * (go("press", 0.05) + read) + read);
            }
            "beam" | "lamp" | "card" => s += 2.0 * go("sled", 175.0) + 4.0 * go("press", 12.0) + 6.0 * read,
            _ => {
                let down = geo(d, "metal_z") - geo(d, "plane_z");
                s += 2.0 * go("sled", 150.0)
                    + 2.0 * go("press", down)
                    + n.len() as f64 * (go("press", 0.3) + read)
                    + 60.0 * go("press", 0.05);
            }
        }
        let name = format!("calibrate {}", &r["sensor"]);
        let tray =
            rows(d, "tray").iter().find(|t| t["sensor"] == r["sensor"]).map_or(1.0, |t| t.f("columns") * t.f("rows"));
        // what has no pocket is laid in by a person
        let carry = lists.get(&name).map_or(60.0, |l| {
            array(l).iter().map(|m| m["seconds"].as_f64().expect("seconds")).sum::<f64>() / tray + 0.8 * 4.0
        });
        let pieces = r.f("pieces");
        total += (pieces * (s + carry) + (pieces / tray).ceil() * 300.0) / 3600.0;
        parts.push(format!("{} {pieces} x {:.0} s", &r["sensor"], s + carry));
    }
    most("sensor_maker.hours", "Time to calibrate all sensors of one line", total, "h", 12.0)
        .worst(parts.join(", "))
        .basis("steps of Control/calibrator.py and moves of plan.json, 5 min to change an insert (assumed). Limit: half of one of the 30 days")
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = references(d);
    out.push(torque(d));
    out.extend(lever(d));
    out.extend(press(d));
    out.extend([overload(d), places(d), nests(d), light(d), home(d), wiring(d), hours(d)]);
    out.extend([
        finisher::threads(d, "N22", "sensor_maker"),
        finisher::holes(d, "N22", "sensor_maker"),
        finisher::price(d, "N22", "sensor_maker", 700.0),
    ]);
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::faults;
    use crate::judge::Status;

    #[test]
    fn every_fault_of_the_sensor_maker_is_noticed() {
        let d = Design::here();
        let now = run(&d);
        now.iter().for_each(|f| println!("{}", f.line()));
        let mine: Vec<_> = faults::list().into_iter().filter(|f| f.notices.starts_with("sensor_maker.")).collect();
        for f in &now {
            assert!(f.status != Status::Fail, "{}", f.id);
            assert!(mine.iter().any(|m| m.notices == f.id), "no planted fault for {}", f.id);
        }
        for f in mine {
            let after = run(&d.with(f.table, f.change.clone()));
            let hit = after.iter().find(|r| r.id == f.notices).expect("a result with that name");
            assert_eq!(hit.status, Status::Fail, "not noticed: {}", f.name);
        }
    }
}
