//! Single questions to the simulated factory that need no control program: a stop, a power cut, a short circuit, a hot
//! day, an oven that nobody has measured yet. Whole runs with the control program are judged in `scenes`.

use super::values::{Dice, Values};
use super::{Case, events, heat, margin, power, recipe};
use crate::judge::{Finding, Worst, least, most, none, round};
use crate::table::Design;

const CASES: [&str; 2] = ["likely", "bad"];
const ONE_IN_20: &str = "one draw of the unknown values in twenty may be worse, physics/parameters.csv";

/// Where a motor turns by other counts than the control program reckons with, every place is wrong.
fn counts(c: &Case) -> Finding {
    let m = c.motors();
    none(
        "physics.counts",
        "Motors whose gearing does not give the counts that the program reckons with",
        "motors",
        &m.wrong_counts(),
        4,
    )
    .basis(format!("{} motors: lead, tooth count and gearhead of the lists against Control/plant.json", m.all.len()))
}

/// The torque that a motor can give against what its hardest move needs, for two thousand sets of unknown values.
fn margins(c: &Case) -> Vec<Finding> {
    let all = margin::all(c);
    let weak = &all[0];
    let mut likely = Worst::least();
    all.iter().for_each(|m| likely.see(m.likely, &m.axis));
    vec![
        least(
            "physics.torque_likely",
            "Torque of the motor over the torque of its hardest move, middle of all draws",
            likely.value(),
            "x",
            1.1,
        )
        .worst(likely.at)
        .basis(
            "mass, screw, weight, friction and work against the torque curve of the maker, every moment of the move",
        ),
        least("physics.torque_sure", "The same, but only one draw in twenty is worse", weak.low, "x", 1.0)
            .worst(format!("{}, too weak in {:.1} % of the draws", weak.axis, weak.weak_pct))
            .basis(ONE_IN_20)
            .note(format!(
                "For {} the value {} matters most. Trial {} measures it",
                weak.axis, weak.matters, weak.trial
            )),
    ]
}

/// A stop and a power cut in the middle of the fastest move of every axis, upwards and downwards.
fn stops(d: &Design) -> Vec<Finding> {
    let ran: Vec<(&str, bool, bool, events::Event)> = std::thread::scope(|s| {
        let one = |case, cut, up| (case, cut, up, events::halfway(&Case::new(d, case, &[]), up, cut));
        let ways = CASES
            .iter()
            .flat_map(|c| [(false, false), (false, true), (true, false), (true, true)].map(|(cut, up)| (*c, cut, up)));
        let running: Vec<_> = ways.map(|(c, cut, up)| s.spawn(move || one(c, cut, up))).collect();
        running.into_iter().map(|t| t.join().unwrap()).collect()
    });
    let (mut past, mut time, mut servo, mut step) = (Worst::most(), Worst::most(), Worst::most(), Worst::most());
    for (case, cut, up, e) in &ran {
        let when = format!(
            "{} {}, {case} values",
            if *cut { "power cut" } else { "stop" },
            if *up { "upwards" } else { "downwards" }
        );
        for a in &e.axes {
            past.see(a.beyond, format!("{}, {when}", a.axis));
            time.see(a.seconds, format!("{}, {when}", a.axis));
        }
        for (name, is_servo, v) in &e.volts {
            if *is_servo { &mut servo } else { &mut step }.see(*v, format!("{name}, {when}"));
        }
    }
    let logic = d.rows("Electrical/Safety/logic.csv");
    let still = logic.iter().find(|r| &r["name"] == "STILL").map(|r| r.f("value"));
    let trip = Case::new(d, "bad", &[]).p.get("drive.high_V");
    let how = "all axes at their highest speed at the same moment, eight runs";
    vec![
        most(
            "physics.stop_end",
            "Way of an axis past the end of its travel after a stop or a power cut",
            past.value(),
            "mm",
            0.0,
        )
        .worst(past.at)
        .basis(how),
        most(
            "physics.stop_time",
            "Time until the last axis stands, over the time after which the door locks open",
            still.and_then(|s| Some(time.value()? / s)),
            "x",
            0.5,
        )
        .worst(format!("{}: {:.1} s", time.at, time.v))
        .basis(format!("{how}. Locks: STILL in Electrical/Safety/logic.csv")),
        most(
            "physics.stop_volts",
            "Highest voltage at the step drives while loads slow down or sink",
            step.value(),
            "V",
            trip,
        )
        .worst(step.at)
        .basis("energy of the moving loads into the capacitors, brake choppers of the buying list"),
        most(
            "physics.stop_volts_servo",
            "Highest voltage behind the servo drives while loads slow down or sink",
            servo.value(),
            "V",
            400.0,
        )
        .worst(servo.at)
        .basis("the same. Drives of this kind trip at about 410 V")
        .note("Trip voltage and resistor to be checked in the manual of the drive"),
    ]
}

/// The power goes while everything stands and holds its load.
fn sinks(d: &Design) -> Vec<Finding> {
    let (mut far, mut falls) = (Worst::most(), vec![]);
    for case in CASES {
        for (axis, mm, still_falls) in events::drop(&Case::new(d, case, &[])) {
            far.see(mm, format!("{axis}, {case} values"));
            if still_falls {
                falls.push(format!("{axis}, {case} values"));
            }
        }
    }
    vec![
        none("physics.loads_fall", "Loads that still sink two seconds after the power went", "loads", &falls, 3)
            .basis("spring brakes, gearing, weight"),
        most("physics.loads_sink", "How far a load sinks before its brake grips", far.value(), "mm", 1.0)
            .worst(far.at)
            .basis("hold-up time of the supplies and closing time of the brakes")
            .note(
                "1 mm: a finger that rests under a tool is squeezed, not crushed. The doors are locked at that moment",
            ),
    ]
}

/// A short circuit at the far end of every feed, and all supplies switched on at once.
fn wires(d: &Design) -> Vec<Finding> {
    let (mut heat, mut inrush, mut taken) = (Worst::most(), Worst::most(), vec![]);
    for case in CASES {
        let p = Case::new(d, case, &[]).p;
        for s in power::shorts(d, &p) {
            heat.see(s.cable, format!("{}, {case} values", s.feed));
            if !s.alone && case == "likely" {
                taken.push(format!("{} takes {} with it", s.feed, s.supply));
            }
        }
        power::switch_on(d, &p).into_iter().for_each(|(phase, a)| inrush.see(a, format!("{phase}, {case} values")));
    }
    vec![
        most("physics.short_heat", "Heat in the cable of a short circuit over what the cable bears", heat.value(), "x", 1.0)
            .worst(heat.at)
            .basis("I²t ≤ k²S², k = 115, IEC 60364-5-54. Fuses: ISO 8820-3"),
        none("physics.short_alone", "Feeds whose short circuit also switches off their neighbours", "feeds", &taken, 4)
            .basis("time of the fuse at 105 to 130 % of the supply against the 3 s after which an NDR-480 gives up")
            .note("Nothing gets hot or moves. The other machines on that supply stop too, and it takes longer to find the place"),
        most("physics.inrush", "Current of all supplies in the first moment over what the main contactors can switch on", inrush.value().map(|a| a / power::LC1D25_MAKES), "x", 0.8)
            .worst(format!("{}: {:.0} A", inrush.at, inrush.v))
            .basis("data sheets of NDR-480 and LC1D25"),
    ]
}

/// N08 puts a part where the camera saw the marks of the board. What is left: the repeat of the screws, the camera, the pitch
/// that teaching does not take away, and the shaft that hangs back a little.
fn placing(c: &Case) -> Finding {
    let m = c.motors();
    let way = m.all.iter().filter(|x| x.machine == "N08" && !x.turns && x.dir != 'z');
    let lead = way.map(|x| x.per_rad * std::f64::consts::TAU * 1000.0).fold(0.0, f64::max); // mm for a turn
    let mut dice = Dice::new(3);
    let error = |p: &Values| {
        let by_chance = 2.0 * p.get("place.screw_mm").hypot(p.get("place.camera_mm")); // two sigma
        let always = p.get("place.pitch_um_m") / 1000.0 * 0.3 * p.get("place.taught_share"); // over 300 mm
        2f64.sqrt() * (by_chance + always + lead / 360.0 * p.get("drive.stiff_deg") * 0.1) // both axes, a tenth of the full torque
    };
    let mut all: Vec<f64> = (0..2000).map(|_| error(&c.p.draw(&mut dice, None))).collect();
    all.sort_by(f64::total_cmp);
    most("physics.placing", "How far beside its pads N08 puts a part of the size 0805", all[1900], "mm", 0.31)
        .worst(format!("likely {:.2} mm", error(&c.p)))
        .basis(format!("a quarter of the width of 1.25 mm may hang over, IPC-A-610 class 3. {ONE_IN_20}"))
        .note("Trials T10 and T13 measure screw and camera")
}

/// The recipe can be tuned only if the oven is strong and even enough. Nobody has measured the oven yet, so many are tried.
fn oven(c: &Case) -> Finding {
    let (h, r) = (recipe::Heater::read(c.d), recipe::Recipe::read(c.d));
    let able = recipe::able(&c.p, h, &r, 96);
    let (as_is, why) = recipe::sure(&c.p, h, &r, 400);
    // rounded, so that another computer comes to the same number
    least("physics.oven_able", "Share of the possible ovens for which some recipe keeps to the data sheet of the paste", round(able, 1), "", 0.95)
        .worst(why.first().map_or(String::new(), |w| format!("most often out without tuning: {}", w.0)))
        .basis(format!("96 ovens with other unknown values, each with its own search. {ONE_IN_20}"))
        .note(format!("The recipe of the list fits about {:.0} % of them as it is. So trial P02 measures the oven first, then verify oven --search finds its recipe", 100.0 * round(as_is, 1)))
}

/// Eight hours of work on a warm day.
fn air(c: &Case) -> Vec<Finding> {
    let table = c.d.rows("Electrical/Cabinets/heat.csv");
    let hot = Case::new(c.d, "bad", &[]);
    let mut inside = Worst::most();
    let mut one_fan = Worst::most();
    for r in table.iter() {
        let limit = r.f("limit_C");
        inside.see(heat::cabinet(r.f("loss_W"), &c.p, r.f("fans")) - limit, &r["cabinet"]);
        one_fan.see(heat::cabinet(r.f("loss_W"), &hot.p, r.f("fans")), &r["cabinet"]);
    }
    let extracted: f64 = c.d.rows("inputs/fumes.csv").iter().map(|r| r.f("air_m3_h")).fold(0.0, f64::max);
    let watts: f64 = table.iter().map(|r| r.f("loss_W")).sum();
    // what a run of the whole line takes on average from the mains ends as heat in the room: 1.4 kWh in 43 minutes
    let line = watts.max(2000.0);
    // the four cells at their usual work, all at the same time. Supplies of this kind take 0.95 of volts times amps as power
    let cells: f64 = c.d.rows("Electrical/Cells/circuits.csv").iter().map(|r| r.f("load_A") * 230.0 * 0.95).sum();
    let alone = heat::room(line, &c.p, extracted, 8.0).last().copied().unwrap();
    let line = line + cells;
    let usual = heat::room(line, &c.p, extracted, 8.0).last().copied().unwrap();
    let planned = table.iter().map(|r| r.f("room_C")).fold(f64::INFINITY, f64::min); // what the cabinets were calculated for
    // design/src/hall.py works out the same two days and compares the numbers
    let cold = |outside: f64, inside: f64| {
        let people = c.p.get("room.people_W") + c.p.get("room.lights_W");
        (line + people + (extracted * 0.33 + c.p.get("room.wall_W_K")) * (outside - inside)) / 1000.0
    };
    vec![
        most("physics.cabinet_air", "Air in the warmest cabinet against its limit", inside.value(), "K", 0.0)
            .worst(format!("{}. At {:.0} °C in the room and weak fans: {:.0} °C", inside.at, hot.p.get("air.room_C"), one_fan.v))
            .basis("losses, fans and limits of Electrical/Cabinets/heat.csv, painted walls")
            .note("The air flow of the fans behind their mats is assumed"),
        most("physics.room", "Room after eight hours of work on a day of 28 °C, without cooling", usual, "°C", planned)
            .worst(format!("cooling of {:.1} kW keeps it at 28 °C in the mean of a day of 30 °C, {:.1} kW at 32 °C when it is 35 °C outside", cold(30.0, 28.0), cold(35.0, 32.0)))
            .basis(format!("heat balance: 2 kW of the line, {:.1} kW of the four cells at their usual work, two people, lights, against walls and the air of the extraction. While the cells rest: {alone:.0} °C", cells / 1000.0))
            .note("No room is chosen yet. A closed room of the size of the floor plan is assumed; docs/build-partner.md has the numbers for a whole hall. The limit is the room for which the cabinets were calculated"),
    ]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let c = Case::new(d, "likely", &[]);
    std::thread::scope(|s| {
        let (a, b, e, f) = (s.spawn(|| margins(&c)), s.spawn(|| stops(d)), s.spawn(|| sinks(d)), s.spawn(|| oven(&c)));
        let mut out = vec![counts(&c)];
        out.extend(a.join().unwrap());
        out.extend(b.join().unwrap());
        out.extend(e.join().unwrap());
        out.extend(wires(d));
        out.push(f.join().unwrap());
        out.push(placing(&c));
        out.extend(air(&c));
        out
    })
}
