//! The light gate G1 (electronics/G1): lists and files, light in reserve at every place of the design, other light, time to switch with the real
//! program, output, heat and room.
//!
//! Nothing here comes from the design programs in electronics/G1 and electronics/tools_light. Only their tables are read.

use g1_core::{Guard, Variant};

use crate::faults::{Fault, every, first, is, more, set};
use crate::judge::{Finding, Worst, least, missing, most, none};
use crate::models::sensor_board::{self, Board};
use crate::physics::light_beam as light;
use crate::table::{Change, Design, Edit, Row, numbers};

fn board(d: &Design) -> Board<'_> {
    Board { d, area: "light_gate", folder: "G1" }
}

fn used(d: &Design, sensors: &str) -> Vec<Row> {
    board(d).table("use").iter().filter(|r| &r["use"] == "yes" && &r["sensors"] == sensors).cloned().collect()
}

/// Sender and receiver look past each other by this much: printed holder and cap, assumed.
const ASKEW: f64 = 3.0;
/// Reserve for a slightly dirty place: guide of a maker of light gates (Banner, excess gain).
const DIRTY: f64 = 5.0;

fn budget(d: &Design) -> Vec<Finding> {
    let b = board(d);
    let on = f64::from(light::BEAM.0) / 10.0; // nW/mm2, 1000 in the table are 100
    let mut reserve = Worst::least();
    let mut beside = Worst::most();
    let mut unknown = vec![];
    for r in used(d, "S R") {
        let mm = r.f("at_mm");
        if mm <= 0.0 {
            unknown.push(format!("{} {}", &r["machine"], &r["item"]));
            continue;
        }
        let weak = light::LAMP_WEAK * light::beam(mm, (ASKEW, ASKEW));
        reserve.see(weak / on, format!("{} at {mm} mm: {weak:.0} nW/mm2", &r["machine"]));
        if r.f("next_mm") > 0.0 {
            let deg = (r.f("next_mm") / mm).atan().to_degrees();
            let stray = light::beam(mm.hypot(r.f("next_mm")), (deg, deg));
            beside.see(
                stray / (f64::from(light::BEAM.1) / 10.0),
                format!("{}: {stray:.2} nW/mm2 at {deg:.0} degrees", &r["machine"]),
            );
        }
    }
    // the farthest place that still has this reserve
    let reach =
        (100..1000).rev().find(|mm| light::LAMP_WEAK * light::beam(f64::from(*mm), (ASKEW, ASKEW)) / on >= DIRTY);
    // surfaces: N22 calls white paper at 15 mm 1000. White paper has to switch from 2 to 25 mm, like the bought one
    let unit = light::echo(15.0, 0.85, 25.0);
    let mut near = Worst::least();
    for i in 2..=25 {
        let v = light::echo(f64::from(i), 0.85, 25.0) / unit * 1000.0;
        near.see(v / f64::from(light::NEAR.0), format!("white paper at {i} mm: {v:.0} against {}", light::NEAR.0));
    }
    let mut need = Worst::most();
    for r in used(d, "X") {
        let white = f64::from(light::NEAR.0) / 1000.0 * unit / light::echo(r.f("at_mm"), 1.0, 25.0);
        need.see(white, format!("{} at {} mm", &r["machine"], &r["at_mm"]));
    }
    // lamp current from the parts: the store sinks by the charge of a flash, and by what the mean current loses in R1
    let mean = light::AMPS * f64::from(g1_core::FLASH) / f64::from(g1_core::PERIOD);
    let amps = (3.3 - mean * b.resistor("R1") - light::AMPS * 2.5e-6 / 10e-6 - 1.35 - 0.25) / b.resistor("R2");
    vec![
        least("light_gate.lamp", "Current of a flash over what the light is worked out with", amps / light::AMPS, "x", 0.95)
            .worst(format!("{:.0} mA against {:.0}", amps * 1000.0, light::AMPS * 1000.0))
            .basis("(3.3 V - loss in R1 - lamp 1.35 V - transistor 0.25 V) / R2, parts.csv. Lamp: data sheet of the VSMB2020X01"),
        least("light_gate.reserve", "Light in reserve for dust, over the light that switches", reserve.value(), "x", DIRTY)
            .worst(reserve.at)
            .basis("40 mW/sr at 100 mA / distance squared, weakest lamp (half), 3 degrees askew, against the 37 nW/mm2 that N22 sets")
            .note(format!("5 is the rule for a slightly dirty place, 10 for a dusty one (Banner). It holds up to {} mm. That is why N18 with 600 mm keeps the bought pair", reach.unwrap_or(0))),
        if unknown.is_empty() {
            most("light_gate.distance", "Places without a known distance", 0.0, "places", 0.0).basis("use.csv")
        } else {
            missing("light_gate.distance", "Is the light enough at the places where the design gives no distance?", "use.csv",
                &format!("{}: up to {} mm it is", unknown.join(", "), reach.unwrap_or(0)))
        },
        most("light_gate.neighbour", "Light of the sender next door over the light at which a gate lets go", beside.value(), "x", 0.5)
            .worst(beside.at)
            .basis("the same formula at the angle of the neighbour, 2 % of the light outside of the lens (assumed)"),
        least("light_gate.near", "Light from white paper, 2 to 25 mm, over the light that switches", near.value(), "x", 1.0)
            .worst(near.at)
            .basis("lamp and eye 3.7 mm apart, both lobes from the data sheets, matt surface of 50 x 50 mm added up in 3,600 squares"),
        missing("light_gate.dark", "Do the real pieces send back enough light?", "no measured value of any piece at 940 nm",
            &format!("The matt share of the surface has to be at least {:.2} ({}). Anodised black, black plastic and polished metal at an angle may fail. N22 can set a lower limit for a place", need.v, need.at)),
    ]
}

fn other_light(d: &Design) -> Vec<Finding> {
    let b = board(d);
    let bought = b.table("bought");
    let mut full = Worst::least();
    for r in bought.iter() {
        full.see(
            light::blinding(110.0, 0.35) / r.f("sun_lux"),
            format!("sun {:.0} against {} lx", light::blinding(110.0, 0.35), &r["sun_lux"]),
        );
        full.see(
            light::blinding(20.0, 0.4) / r.f("lamp_lux"),
            format!("filament lamp {:.0} against {} lx", light::blinding(20.0, 0.4), &r["lamp_lux"]),
        );
    }
    // the light that switches, on both sides, with lamps that swing
    let mut g = light::set(Variant::Receiver, light::steps(100.0), 1000, light::BEAM, 1).expect("N22 cannot set it");
    // the weakest light of all places in use.csv with half of it lost to dust
    let there = light::steps(DIRTY / 2.0 * f64::from(light::BEAM.0) / 10.0);
    let mut good = |swing: f64, us: f64| {
        g.front.swing = (swing, us);
        g.front.ground = 300.0;
        light::wrong(&mut g, 0.0, true, 1500) + light::wrong(&mut g, there, false, 1500) == 0
    };
    // a filament lamp that fills a third of the eye and swings by a quarter
    let slow: Vec<String> =
        [100.0, 200.0].into_iter().filter(|hz| !good(400.0, 1e6 / hz)).map(|hz| format!("{hz} Hz")).collect();
    // white lamps behind an electronic supply: how much may swing?
    let mut fast = Worst::least();
    for khz in [1.0, 8.33, 20.0, 40.0, 59.0] {
        let most = (1..=60).map(f64::from).take_while(|s| good(*s, 1000.0 / khz)).last().unwrap_or(0.0);
        fast.see(most / light::steps(1.0) / 1000.0 * 300.0 / 0.005, format!("{khz} kHz: {most} steps"));
    }
    g.front.swing = (0.0, 100.0);
    let quiet = light::wrong(&mut g, there, false, 50_000) + light::wrong(&mut g, 0.0, true, 50_000);
    vec![
        least("light_gate.full", "Other light that fills the eye, over what the bought one bears", full.value(), "x", 1.0)
            .worst(full.at)
            .basis("3.3 V / 100 kOhm / 12 uA for 1 mW/cm2 (VEMD2020X01). Sun 110 lm/W with 35 %, filament 20 lm/W with 40 % of its power where the eye sees")
            .note("Straight into the eye. White LED lamps send almost nothing at 940 nm. A receiver that is blind reports a broken beam, so the machine stops"),
        none("light_gate.swing", "Filament lamps that make the gate give a wrong answer", "lamps", &slow, 4)
            .basis("program of the sensor in the simulation, 400 of 4096 steps swinging at 100 and 200 Hz, beam broken and 2.5 times the light that switches"),
        least("light_gate.supplies", "White light with an electronic supply that the gate bears", fast.value(), "lx", 1000.0)
            .worst(fast.at)
            .basis("the same at 1 to 59 kHz. 300 lm/W and 0.5 % of the power near 940 nm, all of it swinging (assumed, white LED). Limit: a well lit bench")
            .note("More of it only stops the machine: the gate reports a broken beam"),
        most("light_gate.wrong", "Wrong answers without such a lamp", quiet as f64, "of 100,000", 0.0)
            .basis("the same, noise of the light and of the converter"),
    ]
}

fn switching(d: &Design) -> Vec<Finding> {
    let limit = board(d).table("bought").iter().map(|r| r.f("switch_us")).fold(f64::INFINITY, f64::min);
    let mut slow = Worst::most();
    let mut g = light::set(Variant::Receiver, light::steps(100.0), 1000, light::BEAM, 1).expect("N22 cannot set it");
    slow.see(light::slowest(&mut g, light::steps(light::beam(288.0, (0.0, 0.0)))), "receiver at 288 mm");
    let unit = light::steps(light::echo(15.0, 0.85, 25.0));
    let mut g = light::set(Variant::Surface, unit, 1000, light::NEAR, 1).expect("N22 cannot set it");
    slow.see(light::slowest(&mut g, unit), "surface at 15 mm");
    vec![
        most("light_gate.time", "Longest time from a change of the light to the output", slow.value(), "us", limit)
            .worst(slow.at)
            .basis("program of the sensor in the simulation, change at any moment, limit from the sheet of the bought ones"),
    ]
}

fn output(d: &Design) -> Vec<Finding> {
    let b = board(d);
    let sense = b.resistor("R5");
    // diode 0.4 V, transistor 0.1 V at 10 mA and 0.25 V at 50 mA: usual curves
    let loss = |a: f64, t: f64| 0.4 + a * sense + t;
    let limit = 0.65 / sense;
    // the guard in the program: wire at 0 V all the time
    let mut guard = Guard::default();
    let share = (0..10_000).filter(|_| guard.step(true, false)).count() as f64 / 10_000.0;
    // BC857BS: 300 mW at 25 °C and 150 °C at most: 417 K/W. 40 K/W for a pulse of 0.4 ms, usual for this case
    let watts = 24.0 * 1.1 * limit;
    let hot = watts * share * 417.0 + watts * 40.0;
    let diode =
        b.table("parts").iter().find(|r| &r["kind"] == "SCH").map(|r| r["what"].to_string()).unwrap_or_default();
    let back = numbers(&diode, &[' ', ',']).into_iter().find(|v| *v > 5.0);
    // regulator: processor 7 mA at 64 MHz, lamp in the mean, small lamp 1 mA. TPS709 in SOT-23-5: 212 K/W
    let mean = light::AMPS * f64::from(g1_core::FLASH) / f64::from(g1_core::PERIOD);
    let rise = (24.0 * 1.2 - 0.4 - 3.3) * (0.007 + mean + 0.001) * 212.0;
    let pin = 24.0 * 1.2 * b.resistor("R11") / (b.resistor("R10") + b.resistor("R11"));
    vec![
        most("light_gate.loss", "Loss of the output at 10 mA", loss(0.010, 0.1), "V", 1.0)
            .worst(format!("{:.2} V at 50 mA, where the sheet of the bought one promises 1.0", loss(0.050, 0.25)))
            .basis("diode + R5 + transistor. The inputs of the design take less than 10 mA"),
        least("light_gate.output_mA", "Current at which the output takes itself back", limit * 1000.0, "mA", 50.0)
            .basis("0.65 V / R5, parts.csv. Limit: the bought one gives 50 mA"),
        most("light_gate.short_K", "Rise of the output transistor in a short", hot, "K", 105.0)
            .worst(format!("on for {:.1} % of the time with {watts:.1} W", share * 100.0))
            .basis("guard of the program itself, 417 K/W (data sheet) for the mean and 40 K/W (usual) for the pulse. 150 °C less 45 °C of air"),
        least("light_gate.polarity", "Voltage that the diode holds with the wires swapped, over the highest supply", back.map(|v| v / 28.8), "x", 1.0)
            .worst(diode)
            .basis("parts.csv, 24 V + 20 %"),
        most("light_gate.pin", "Voltage at the pin that watches the output", pin, "V", 5.5)
            .basis("R10 and R11 at 28.8 V. Data sheet of the STM32G031: pin that takes 5 V, as a digital input"),
        most("light_gate.regulator_K", "Rise of the regulator over the air", rise, "K", 80.0)
            .basis("28.8 V, 7 mA for the processor, lamp and small lamp, 212 K/W on a small board (TPS709). 125 °C less 45 °C of air"),
        most("light_gate.eye_safe", "Infrared light over the exempt limit for the cornea", light::LAMP * light::AMPS / 0.1 / (0.2 * 0.2) / 1000.0 / 100.0, "x", 1.0)
            .basis("IEC 62471: 100 W/m2 at 0.2 m, lamp always on. It is on for 4 % of the time"),
        missing("light_gate.surge", "Does it bear bursts, surges and radio waves on its wires?", "IEC 61000-6-2", "It has a diode and 1 uF, and no surge arrester: there was no room on 10 mm. Try one on a machine with drives, or add an arrester at the rail"),
        missing("light_gate.water", "Does it bear oil, chips and water?", "the bought one is IP67", "The cap is pressed on and not tight. All places in use.csv are dry"),
    ]
}

fn room(d: &Design) -> Finding {
    let b = board(d);
    // the wires bend at the end: 2.5 mm
    let nest = b.table("nest");
    let at = |what: &str, axis: &str| nest.iter().find(|r| &r["what"] == what).map_or(f64::NAN, |r| r.f(axis));
    let mut body = [
        at("corner_high", "x_mm") - at("corner_low", "x_mm") + 2.5,
        at("corner_high", "y_mm") - at("corner_low", "y_mm"),
        at("corner_high", "z_mm") - at("corner_low", "z_mm"),
    ];
    body.sort_by(f64::total_cmp);
    let mut bad = vec![];
    for r in b.table("use").iter().filter(|r| &r["use"] == "yes") {
        let mut space = numbers(&r["space_mm"], &['x']);
        space.sort_by(f64::total_cmp);
        if space.len() != 3 || space.iter().zip(body).any(|(s, b)| *s < b - 1e-6 || b.is_nan()) {
            bad.push(format!("{} {}: {}", &r["machine"], &r["item"], &r["space_mm"]));
        }
    }
    none("light_gate.room", "Places where the gate with its wires does not fit", "places", &bad, 4)
        .worst(if bad.is_empty() { format!("{:.1} x {:.1} x {:.1} mm", body[2], body[1], body[0]) } else { bad.join(", ") })
        .basis("body from nest.csv and 2.5 mm for the wires, against space_mm in use.csv, which is the box of the bought one in the design")
        .note("Longer than the bought one (14.5 mm). The places where it does not fit are marked `no` and keep it")
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = board(d).run();
    out.extend(budget(d));
    out.extend(other_light(d));
    out.extend(switching(d));
    out.extend(output(d));
    out.push(room(d));
    out
}

/// `full` fails today, so no fault can show that it works. `near`, `swing`, `supplies`, `wrong`, `regulator_K` and `eye_safe` have no table behind them.
pub fn faults() -> Vec<Fault> {
    const PARTS: &str = "../electronics/G1/parts.csv";
    const USE: &str = "../electronics/G1/use.csv";
    let fault = |name, table, change: Change, notices| Fault { name, table, change: Edit::Rows(change), notices };
    let part = |kind: &'static str, what: &'static str| first(is("kind", kind), set("what", what));
    let mut all = sensor_board::faults("light_gate", "G1");
    all.extend([
        fault("lamp with 22 Ohm", PARTS, part("R15", "resistor 0402, 22 Ohm 1 %"), "light_gate.lamp"),
        fault(
            "sender and receiver 600 mm apart",
            USE,
            first(is("machine", "N13"), set("at_mm", "600")),
            "light_gate.reserve",
        ),
        fault(
            "a second pair 20 mm beside the first",
            USE,
            first(is("machine", "N02"), set("next_mm", "20")),
            "light_gate.neighbour",
        ),
        fault(
            "a bought gate that switches in 0.3 ms",
            "../electronics/G1/bought.csv",
            every(set("switch_us", "300")),
            "light_gate.time",
        ),
        fault("91 Ohm in the output", PARTS, part("R9R1", "resistor 0402, 91 Ohm 1 %"), "light_gate.loss"),
        fault("15 Ohm in the output", PARTS, part("R9R1", "resistor 0402, 15 Ohm 1 %"), "light_gate.output_mA"),
        fault("4.7 Ohm in the output", PARTS, part("R9R1", "resistor 0402, 4.7 Ohm 1 %"), "light_gate.short_K"),
        fault("a diode of 20 V", PARTS, part("SCH", "Schottky diode 20 V 1 A"), "light_gate.polarity"),
        fault("47 kOhm at the pin", PARTS, part("R22K", "resistor 0402, 47 kOhm 1 %"), "light_gate.pin"),
        fault(
            "a gate 8 mm longer",
            "../electronics/G1/nest.csv",
            first(is("what", "corner_high"), more("x_mm", 8.0)),
            "light_gate.room",
        ),
    ]);
    all
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::judge::Status;

    #[test]
    fn what_fails_and_what_nobody_knows() {
        let found = run(&Design::here());
        found.iter().for_each(|f| println!("{}  {} | {}", f.line(), f.worst, f.note));
        let not = |s: Status| found.iter().filter(|f| f.status == s).map(|f| f.id.as_str()).collect::<Vec<_>>();
        assert_eq!(not(Status::Fail), ["light_gate.full", "light_gate.supplies"]);
        assert_eq!(
            not(Status::NoData),
            [
                "light_gate.oven_unknown",
                "light_gate.reels",
                "light_gate.distance",
                "light_gate.dark",
                "light_gate.surge",
                "light_gate.water"
            ]
        );
    }
}
