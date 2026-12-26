//! C1, the calibrator card in the nest of N22: how well it measures a voltage, a current and a force, whether it follows the glass scale, whether its feed is enough for each sensor, and whether its registers are what the table says.

use sense::{Sensor, Table};

use c1_core::job::why;

use super::nest_bench::{BOW, Bench, CONVERTER, GAIN, NO_ERRORS, OUT_UV, Piece, RANGE};
use super::panel::{Panel, Planter, remember};
use super::two_coils::value;
use super::{force_button, metal_switch};
use crate::faults::{Fault, first, is, set};
use crate::judge::{Finding, Worst, least, missing, most, none};
use crate::table::{Design, found, num};

/// Texas Instruments SBAS501C, ADS1220: 4 ppm/K, bent by 15 ppm of the full scale. In %.
const CONVERTER_DRIFT: f64 = 0.0004;
const BENT: f64 = 0.0015;
/// Warmth of the workshop: 15 to 35 °C.
const KELVIN: f64 = 10.0;
/// Thin film resistors of 25 ppm/K, in % for one kelvin.
const FILM: f64 = 0.0025;
/// A calibration has to be four times better than what it calibrates: 1 % for both sensors with a force or a distance.
const FOURTH: f64 = 0.25;
/// Voltage between base and emitter of the transistor that limits the current of the nest: 0.65 V, less by 2 mV for each kelvin, 50 mV from piece to piece.
const LIMITS: (f64, f64) = (0.65 - 0.05 - 0.02, 0.65 + 0.05 + 0.02);
/// Conversions in one reading of 0.2 s: 330 in a second, two channels share them with a third.
const READINGS: f64 = 28.0;
const TIME: u16 = 200;

/// A sensor that only gives a voltage.
struct Fixed {
    volts: f64,
    table: Table,
}

impl Sensor for Fixed {
    fn who(&self) -> (u8, u8) {
        (4, 1)
    }
    fn version(&self) -> u16 {
        100
    }
    fn chip(&self) -> [u8; 12] {
        [1; 12]
    }
    fn raw(&mut self, _: u8) -> (i32, u16, i16) {
        (0, 1, 250)
    }
    fn store(&mut self, t: &Table) -> bool {
        self.table = *t;
        true
    }
    fn value(&mut self) -> (Option<i32>, bool) {
        (Some(0), false)
    }
    fn limit(&mut self, _: i32, _: i32) -> bool {
        true
    }
    fn hold(&mut self, _: i32) {}
}

impl Piece for Fixed {
    fn ms(&mut self, _: u32, _: f64, _: f64, _: f64) -> f64 {
        self.volts
    }
}

fn bench(volts: f64) -> Bench<Fixed> {
    let mut b = Bench::new(Fixed { volts, table: Table::default() }, NO_ERRORS);
    b.put(0x100, 1);
    b.put(0x103, TIME);
    b.run(600);
    b
}

/// Tolerance in % that stands in the list of parts, as in "47 k 0.1 %".
fn tolerance(d: &Design, kind: &str, column: &str) -> f64 {
    let parts = d.rows("../electronics/C1/parts.csv");
    let text = parts.iter().find(|r| &r["kind"] == kind).map_or("", |r| &r[column]);
    found(r"([\d.]+) %", text).map_or(f64::NAN, |t| num(&t))
}

/// Expanded uncertainty with k = 2 of errors that lie anywhere within their limits: 2 x root of the sum of a²/3.
fn together(limits: &[f64]) -> f64 {
    2.0 * (limits.iter().map(|a| a * a / 3.0).sum::<f64>()).sqrt()
}

/// Every register of the table is asked of the real program: it answers, its limits hold, and none lies on another.
fn registers(d: &Design) -> Vec<String> {
    let mut b = bench(1.0);
    let mut bad = vec![];
    let hex = |s: &str| u16::from_str_radix(s.trim_start_matches("0x"), 16).unwrap_or(0xFFFF);
    let mut end = 0u32;
    for r in d.rows("../electronics/C1/registers.csv").iter() {
        let (at, words, name, access) = (hex(&r["register"]), r.f("words") as u16, &r["name"], &r["access"]);
        if u32::from(at) < end {
            bad.push(format!("{name} lies on the one before"));
        }
        end = u32::from(at) + u32::from(words);
        if access != "W" && (0..words).any(|i| b.get(at + i).is_none()) {
            bad.push(format!("{name} does not answer"));
        }
        if access == "R" && words == 1 && b.put(at, 0) {
            bad.push(format!("{name} can be written"));
        }
        if r["least"].is_empty() || name == "job" {
            continue;
        }
        let (low, high) = (r.f("least"), r.f("most"));
        let mut write = |v: f64| match words {
            1 if (0.0..=65535.0).contains(&v) => b.put(at, v as u16),
            2 if v.abs() <= 2_147_483_647.0 => b.put_long(at, v as i32),
            _ => v == low, // does not fit into the register
        };
        // a free frame is on the wire for a while, and a new address would end the talk
        let fits = match name {
            "address" => true,
            "send_count" => {
                let one = write(low);
                b.run(200);
                let two = b.put(at, high as u16);
                b.run(200);
                one && two
            }
            _ => write(low) && write(high),
        };
        let mut write = |v: f64| match words {
            1 if (0.0..=65535.0).contains(&v) => b.put(at, v as u16),
            2 if v.abs() <= 2_147_483_647.0 => b.put_long(at, v as i32),
            _ => v == low,
        };
        if !fits {
            bad.push(format!("{name} refuses its own limits"));
        }
        if write(high + 1.0) || low >= 1.0 && write(low - 1.0) {
            bad.push(format!("{name} takes more than its limits"));
        }
        // leave it as it was after the start
        let first = [("time", 200.0), ("cell", 1.0), ("nest_supply", 1.0), ("output", 0.0)];
        if let Some((_, v)) = first.iter().find(|f| f.0 == name) {
            write(*v);
        }
    }
    bad
}

/// The jobs and the reasons in jobs.csv against the program: reasons that can be made on the bench are made.
fn jobs(d: &Design) -> Vec<String> {
    let t = d.rows("../electronics/C1/jobs.csv");
    let text = |n: u16| t.iter().find(|r| r.cells()[0] == n.to_string()).map(|r| r.cells()[1].to_string());
    let mut bad: Vec<String> =
        (0..=9).filter(|n| text(*n).is_none()).map(|n| format!("job {n} is not listed")).collect();
    let mut b = bench(1.0);
    b.put(0x100, 0);
    b.run(100);
    let mut see = |got: u16, name: &str| {
        if text(got).as_deref() != Some(name) {
            bad.push(format!("reason {got} should be '{name}'"));
        }
    };
    see(b.job(1), "no supply");
    b.put(0x100, 1);
    b.run(300);
    b.put(0x209, 2);
    see(b.job(3), "not rising");
    b.put(0x208, 2);
    b.force = 2.0 * RANGE[0];
    b.run(300);
    see(b.job(2), "out of range");
    for (n, name) in [
        (why::NO_ANSWER, "no answer"),
        (why::BAD_ANSWER, "bad answer"),
        (why::REFUSED, "refused"),
        (why::NOT_STILL, "not still"),
        (why::NOISY, "noisy"),
        (why::NOT_KEPT, "not kept"),
        (why::NO_REFERENCE, "no reference"),
    ] {
        see(n, name);
    }
    bad
}

/// The load card and its limits: two bridges, the current of contact 5, the resistor that says C1.
fn stand(d: &Design) -> Vec<String> {
    let card = d.rows("../electronics/C1/load_card.csv");
    let pads = d.rows("../electronics/C1/field.csv");
    let pad = |net: &str| pads.iter().find(|r| &r["net"] == net).map_or("0V".to_string(), |r| r["pad"].to_string());
    let ohm = |a: &str, b: &str| {
        let r = card.iter().find(|r| r["pad"] == *a && r["to"] == *b);
        let text = r.map_or("", |r| &r["through"]);
        let k = if text.contains("kOhm") { 1e3 } else { 1.0 };
        found(r"^([\d.]+) ", text).map_or(f64::NAN, |v| num(&v) * k)
    };
    let mut bad = vec![];
    let steps = d.rows("../electronics/C1/tests.csv");
    let mut see = |what: &str, right: f64, room: f64| {
        let r = steps.iter().find(|r| &r["what"] == what);
        let (low, high) = r.map_or((f64::NAN, f64::NAN), |r| (r.f("low"), r.f("high")));
        // the good value with the errors of the parts passes, and what lies three times as far off does not
        let good = low < right * (1.0 - room) && high > right * (1.0 + room);
        if !(good && low > right * (1.0 - 3.0 * room) && high < right * (1.0 + 3.0 * room)) {
            bad.push(format!("{what}: {right:.4}, limits {low} to {high}"));
        }
    };
    for (i, what) in [(1, "cell1_mV_V"), (2, "cell2_mV_V")] {
        let (a, p, n) = (pad("A33"), pad(&format!("S{i}P")), pad(&format!("S{i}N")));
        let middle = ohm(&p, &n);
        // two and one resistors of 0.1 %, the converter 0.1 %: roots of the squares, and its noise
        see(what, middle / (ohm(&a, &p) + middle + ohm(&n, "0V")) * 1e3, 0.003);
    }
    let shunt = value(d, "C1", "R100R");
    let nest = 24.0 - 0.3 - 0.1;
    see("loop_mA", nest / (ohm(&pad("NEST"), &pad("LOOP")) + shunt) * 1e3, 0.09);
    let kind = 47e3 * 94e3 / (47e3 + 94e3);
    see("7", 3.3 * kind / (kind + ohm(&pad("3V3"), &pad("TYPE"))), 0.03);
    bad
}

/// What the card measures and answers. `need`: highest currents of I1 and F1 in mA.
fn own(d: &Design, need_of: [f64; 2]) -> Vec<Finding> {
    let parts = d.rows("../electronics/C1/parts.csv");
    // OUT: twice 100 k side by side over 47 k
    let (upper, lower) = (value(d, "C1", "R100K") / 2.0, value(d, "C1", "R47K"));
    let ratio = lower / (upper + lower);
    let drift = FILM * KELVIN;
    let share = upper / (upper + lower);
    let reference = [tolerance(d, "REF", "what"), 0.0008 * KELVIN];
    let converter = [CONVERTER * 100.0, CONVERTER_DRIFT * KELVIN, BENT];
    let mut out_parts = vec![tolerance(d, "R100K", "value") * share, tolerance(d, "R47K", "value") * share];
    out_parts.extend([drift * share; 2]);
    out_parts.extend(reference);
    out_parts.extend(converter);
    let mut loop_parts = vec![tolerance(d, "R100R", "value"), drift];
    loop_parts.extend(reference);
    loop_parts.extend(converter);
    // noise by the sheet, and by the real program on the bench: a constant voltage, forty readings
    let sheet_uv = OUT_UV / ratio / READINGS.sqrt();
    let mut b = bench(2.5);
    let seen: Vec<f64> = (0..40)
        .map(|_| {
            b.run(u32::from(TIME));
            f64::from(b.long(0x0A))
        })
        .collect();
    let mean = seen.iter().sum::<f64>() / 40.0;
    let spread = (seen.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / 39.0).sqrt();
    let bits = |full: f64, noise: f64| (full / (6.6 * noise)).log2();
    let out_bits = bits(5e6, sheet_uv.max(spread));
    let ohm = value(d, "C1", "R100R");
    let loop_bits = bits(20e-3 * ohm * 1e6, OUT_UV / READINGS.sqrt());
    // readings of the real program without any error in the parts
    let mut wrong = Worst::most();
    for volts in [0.5, 2.5, 4.5] {
        let mut b = bench(volts);
        wrong.see((f64::from(b.long(0x0A)) * 1e-6 / volts - 1.0).abs() * 100.0, format!("{volts} V"));
    }
    for (cell, range) in RANGE.iter().enumerate() {
        let mut b = bench(1.0);
        b.put(0x102, cell as u16 + 1);
        b.run(1000);
        b.put(0x106, 1);
        b.force = range / 2.0;
        b.run(1000);
        wrong.see((f64::from(b.long(0x04)) * 1e-3 / range * 2.0 - 1.0).abs() * 100.0, format!("{:.0} N", range / 2.0));
    }
    // reference cells: line and hysteresis, half of BOW each. The slope hangs on a weight or a certificate
    let mut force = Worst::most();
    for (n, r) in [44.0, 222.0, 890.0].iter().zip(d.rows("../electronics/F1/metal.csv").iter()) {
        let range = r.f("range_N");
        let i = usize::from(range <= RANGE[1]);
        let line = BOW[i] / 2.0 * RANGE[i] / range * 100.0;
        // the converter was calibrated together with the small cell and its weight, but not with the certificate of the large one
        let gain = if i == 1 { 0.0 } else { CONVERTER * 100.0 };
        force.see(together(&[line, line, GAIN * 100.0, gain, converter[1]]), format!("{n} N"));
    }
    // scale: one count every 5 us at 200 mm/s. The filter has to settle to 10 % of the step, then 8 clocks at 64 MHz
    let settle = 2.3 * value(d, "C1", "R1K") * value(d, "C1", "C470P") * 1e6 + 0.125;
    let edge = 1e-6 / 0.2 * 1e6;
    let lowest = LIMITS.0 / (value(d, "C1", "R10") * 1.05) * 1e3;
    let highest = LIMITS.1 / (value(d, "C1", "R10") * 0.95) * 1e3;
    let mut need = Worst::most();
    need.see(need_of[0], "I1");
    need.see(need_of[1], "F1");
    // feed: output, nest, and 5 V with scale (80 mA), cells (24 mA), two lamps, processor and the rest, 85 % of the converter
    let five = 0.080 + 3.3 / 350.0 + 3.3 / 1000.0 + 0.060;
    let feed = 0.5 + highest * 1e-3 + five * 5.12 / 24.0 / 0.85;
    let fuse = found(r"^([\d.]+) A", parts.iter().find(|r| &r["kind"] == "PTC").map_or("", |r| &r["value"]));
    let hold = fuse.map_or(f64::NAN, |f| num(&f)) * 0.88;
    let tall = parts.iter().filter_map(|r| r["height_mm"].parse::<f64>().ok()).fold(0.0, f64::max) + 2.0;
    vec![
        least("calibrator.out_bits", "Bits of the voltage at OUT that do not flicker, reading of 0.2 s", out_bits, "bits", 16.0)
            .worst(format!("{:.1} uV by the sheet, {spread:.1} uV of the real program", sheet_uv))
            .basis("TI SBAS501C table 7-1: 19.2 uV at gain 1 and 330 in a second. 6.6 times the noise, as TI counts it"),
        least("calibrator.loop_bits", "The same for the current loop", loop_bits, "bits", 16.0).basis("100 ohm, 20 mA"),
        most("calibrator.reads", "Error of the real program with perfect parts", wrong.value(), "%", 0.02).worst(wrong.at).basis("voltage at OUT and force on both cells, on the simulated bench"),
        most("calibrator.out_error", "Uncertainty of the voltage at OUT, 15 to 35 °C, with two sigma", together(&out_parts), "%", FOURTH)
            .basis("GUM (JCGM 100) 4.3.7: limits as even distributions. Divider, reference REF2025, converter ADS1220. Limit: a quarter of the 1 % of F1"),
        most("calibrator.loop_error", "The same for the current loop", together(&loop_parts), "%", FOURTH).basis("100 ohm 0.1 %, the same reference and converter"),
        most("calibrator.force_error", "Uncertainty of the force on the reference cells, with two sigma", force.value(), "%", FOURTH)
            .worst(force.at)
            .basis("Phidgets 3138 and 3133: line and hysteresis of their pages. Slope 0.05 % assumed, see sensitivity. Limit: a quarter of the 1 % of F1"),
        missing("calibrator.sensitivity", "How many mV/V do the two reference cells give?", "Phidgets 3138 comes with a certificate, 3133 without one. Neither page says how sure the slope is", "put a known weight on each cell and write its reading into the registers 0x0600 to 0x0606. Without that every F1 has the error of the cell"),
        least("calibrator.scale", "Time between two counts at 200 mm/s over what the filter needs", edge / settle, "x", 2.0).basis("1 um, 1 kohm and 470 pF to 90 %, 8 clocks"),
        most("calibrator.nest_feed", "Highest current of a sensor over the lowest limit of the nest", need.value().map(|n| n / lowest), "x", 0.8)
            .worst(need.at)
            .basis(format!("0.58 to 0.72 V over 10 ohm: {lowest:.0} to {highest:.0} mA. F1 and I1 from their own models. T1 and G1 have to stay below the lowest limit too")),
        most("calibrator.nest_most", "Highest current that the nest gives until the program switches it off", highest, "mA", 100.0).basis("the same. Limit: electronics/sensors.md, the pins of the nest bear 1 A"),
        most("calibrator.feed", "Current from 24 V with everything on, over what the fuse holds at 35 °C", feed / hold, "x", 0.9).worst(format!("{feed:.2} A")).basis("output 0.5 A, nest, scale 80 mA, both cells. Fuse loses 12 % at 35 °C, usual curve"),
        most("calibrator.high", "Height with the board", tall, "mm", 40.0).basis("parts.csv. Wires need room beside it, not above"),
        none("calibrator.registers", "Registers of registers.csv that the real program answers in another way", "registers", &registers(d), 5).basis("each one read, and written at its limits and one beyond"),
        none("calibrator.jobs", "Jobs and reasons of jobs.csv that the real program knows otherwise", "lines", &jobs(d), 5).basis("three reasons made on the bench, the others by their number"),
        none("calibrator.tests", "Limits of tests.csv that a good card does not pass, or that let a bad one pass", "limits", &stand(d), 4).basis("load_card.csv and Ohm's law"),
        missing("calibrator.nest_short", "Does the transistor of the nest survive a short to 0 V?", "MMBT5401: no curve for pulses of 10 ms was read", &format!("24 V x {highest:.0} mA for 10 ms, then the program switches it off")),
        missing("calibrator.surge", "Does it pass the tests for touch, burst and radio waves?", "IEC 61000-6-2", "arresters at the 24 V and at RS485, 100 ohm in the wire CAL. Nobody has tested it"),
    ]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let board = Panel { name: "C1", area: "calibrator", old: &[] };
    let need = [metal_switch::need(d), force_button::need(d)];
    let tables: [(&str, &[&str]); 7] = [
        ("../electronics/C1/parts.csv", &["kind", "value", "what", "height_mm"]),
        ("../electronics/C1/registers.csv", &[]),
        ("../electronics/C1/jobs.csv", &[]),
        ("../electronics/C1/tests.csv", &[]),
        ("../electronics/C1/load_card.csv", &[]),
        ("../electronics/C1/field.csv", &[]),
        ("../electronics/F1/metal.csv", &[]),
    ];
    let mut out = remember(d, &tables, &format!("C1 {need:?}"), || own(d, need));
    out.extend(board.run(d));
    out
}

pub fn faults() -> Vec<Fault> {
    let mut p = Planter::new("C1", "calibrator");
    p.shared(false);
    let part = |kind: &'static str, value: &'static str| first(is("kind", kind), set("value", value));
    p.plant(
        "half of the price guessed",
        "parts.csv",
        first(is("group", "assembly"), set("basis", "guess")),
        "price_guess",
    );
    p.plant("a divider of one to twelve", "parts.csv", part("R47K", "4.7 k 0.1 %"), "out_bits");
    p.plant("10 ohm for the current loop", "parts.csv", part("R100R", "10 ohm 0.1 %"), "loop_bits");
    p.plant("a divider of 1 %", "parts.csv", part("R47K", "47 k 1 %"), "out_error");
    p.plant("a shunt of 1 %", "parts.csv", part("R100R", "100 ohm 1 %"), "loop_error");
    p.plant("4.7 nF at the scale", "parts.csv", part("C470P", "4.7 nF C0G 1 %"), "scale");
    p.plant("33 ohm in the feed of the nest", "parts.csv", part("R10", "33 ohm"), "nest_feed");
    p.plant("3.3 ohm in the feed of the nest", "parts.csv", part("R10", "3.3 ohm"), "nest_most");
    p.plant("a fuse of 0.5 A", "parts.csv", part("PTC", "0.5 A 33 V"), "feed");
    p.plant("a coil 45 mm high", "parts.csv", first(is("kind", "IND"), set("height_mm", "45")), "high");
    p.plant(
        "a register at another place",
        "registers.csv",
        first(is("name", "force"), set("register", "0x0040")),
        "registers",
    );
    p.plant(
        "a limit that the program does not know",
        "registers.csv",
        first(is("name", "time"), set("most", "3000")),
        "registers",
    );
    p.plant("two reasons changed over", "jobs.csv", first(is("name", "no supply"), set("name", "noisy")), "jobs");
    p.plant(
        "22 ohm in the bridge of the load card",
        "load_card.csv",
        first(is("through", "10 Ohm 0.1 %"), set("through", "22 Ohm 0.1 %")),
        "tests",
    );
    p.all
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
        assert_eq!(not(Status::Fail), ["calibrator.force_error"]);
        assert_eq!(
            not(Status::NoData),
            ["calibrator.sensitivity", "calibrator.nest_short", "calibrator.surge", "calibrator.oven_unknown"]
        );
    }

    /// JCGM 100, 4.3.7: one error of up to 1 has a standard deviation of 0.577.
    #[test]
    fn even_errors_add_as_squares() {
        assert!((together(&[1.0]) - 2.0 / 3.0f64.sqrt()).abs() < 1e-12);
        assert!((together(&[3.0, 4.0]) - 10.0 / 3.0f64.sqrt()).abs() < 1e-12);
    }
}
