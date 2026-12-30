//! The distance sensor T1 (electronics/T1): lists and files, safety of the lamp, outputs, mirrors, size. `light` puts the sensor with its real
//! program in front of every place of the design, with the rays of physics/triangulation.rs.
//!
//! Nothing here comes from the design programs in electronics/T1 and electronics/tools_light. Only their tables are read.

use std::f64::consts::PI;

use crate::faults::{Fault, every, first, is, set, times};
use crate::judge::{Finding, Worst, missing, most, none};
use crate::models::sensor_board::{self, Board};
use crate::physics::triangulation::{
    self as rays, Bench, LENS_PASS, MIRROR_PASS, Optics, PAPER, RADIANCE, Sensor, Target,
};
use crate::physics::values::Dice;
use crate::table::{Change, Design, Edit, Row};

const VARIANTS: [&str; 4] = ["T30", "T25", "T60", "T100"];

/// Data sheet of the XL-2835SURC-05: 7 cd at 150 mA from a window of 2.74 x 2.14 mm, 200 mA at most, 1.8 to 2.2 V.
const LAMP_LOW_V: f64 = 1.8;
const LAMP_MOST: f64 = 0.200;
/// Class 1 of IEC 60825-1 for steady light of 500 to 700 nm: 0.39 mW through the measuring openings.
const CLASS1_UW: f64 = 390.0;
/// Edmund 54-015: round, 12.5 mm, 90 % of it to be used. It stands at 45 degrees.
const MIRROR: f64 = 12.5 * 0.9 / 2.0;
/// The mirror sits where the design puts it to this many mm.
const AIM: f64 = 0.5;

fn board(d: &Design) -> Board<'_> {
    Board { d, area: "distance", folder: "T1" }
}

/// Power behind the first lens, µW, for lamp light from `area` mm2. The opening of the lens catches the same angle.
fn power(o: &Optics, area: f64) -> f64 {
    let path = o.lens1_y - o.led_y + o.drop;
    1000.0 * RADIANCE * area * o.stop1.0 * o.stop1.1 / (path * path) * LENS_PASS * MIRROR_PASS
}

fn lamp(d: &Design) -> Vec<Finding> {
    let b = board(d);
    // the supply of the lamp: reference 0.765 V of the LMR16006 and its divider
    let volts = 0.765 * (1.0 + b.resistor("R1") / (b.resistor("R2") + b.resistor("R23") + b.resistor("R24")));
    let each: Vec<f64> = ["R3", "R4", "R5"].map(|r| b.resistor(r)).to_vec();
    let amps = |g: f64| (volts * 1.02 - LAMP_LOW_V) * g * 1.01;
    let all: f64 = each.iter().map(|r| 1.0 / r).sum();
    // one resistor shorted: only the coil and the transistor hold the current, at most the 1.2 A at which the LMR16006 limits
    let (normal, fault) = (amps(all), 1.2);
    let mut safe = Worst::most();
    let mut broken = Worst::most();
    for v in VARIANTS {
        let o = Optics::read(d, v);
        let slit = o.slit.0 * o.slit.1;
        safe.see(power(&o, slit) * normal / 0.150, v);
        broken.see(power(&o, slit) * fault / 0.150, format!("{v}: a resistor shorted and the lamp always on"));
        broken.see(power(&o, 2.0 * slit) * normal / 0.150, format!("{v}: slit twice as wide"));
    }
    // IEC 62471, exempt group: burn of the retina at a long look 28,000 / angle W/m2 sr, angle 0.1 rad at most for a large lamp.
    // The hazard of blue light has a weight of 0.001 at 625 nm
    let bare = RADIANCE * 1000.0 * normal / 0.150;
    let limit = 28_000.0 / 0.1;
    vec![
        most("distance.lamp_mA", "Most current through the lamp", normal * 1000.0, "mA", LAMP_MOST * 1000.0)
            .worst(format!("{volts:.2} V, lamp of {LAMP_LOW_V} V"))
            .basis("(5 V supply + 2 % - lamp) / three resistors, parts.csv. Limit: data sheet of the XL-2835SURC-05"),
        most("distance.eye_normal", "Light that leaves the housing, against class 1 of a laser", safe.value().map(|v| v / CLASS1_UW), "x", 1.0)
            .worst(safe.at)
            .basis("radiance 5.0 mW/mm2 sr (7 cd at 150 mA, 238 lm/W) x slit x opening of the first lens, lamp always on. Limit: 0.39 mW, IEC 60825-1")
            .note("A lamp like this no longer falls under the standard for lasers. Held against it all the same, because the sensor replaces lasers of class 2"),
        most("distance.eye_fault", "The same with one fault", broken.value().map(|v| v / CLASS1_UW), "x", 1.0)
            .worst(broken.at)
            .basis("the same, light in step with the current. A lamp gives less at such a current and soon dies"),
        most("distance.eye_bare", "Bare lamp without slit and housing, against the exempt group for lamps", bare / limit, "x", 1.0)
            .worst(format!("{:.0} of {limit:.0} W/m2 sr", bare))
            .basis("IEC 62471, thermal hazard of the retina, 28,000 / 0.1 rad for a look of 10 s and more"),
        missing("distance.eye_tested", "Has a laboratory measured the light of a real piece?", "IEC 62471", "Calculated only. One finished piece has to be measured before anybody looks at it for long or sells it"),
    ]
}

fn outputs(d: &Design) -> Vec<Finding> {
    let b = board(d);
    let gain = 1.0 + b.resistor("R11") / b.resistor("R12");
    let pump = b.resistor("R14") / b.resistor("R13") / b.resistor("R17") * 1000.0;
    let equal = (b.resistor("R14") / b.resistor("R13") - b.resistor("R16") / b.resistor("R15")).abs();
    let bad: Vec<String> = [
        ((gain - 1.75).abs() > 0.002, format!("volts: x {gain:.3} instead of 1.750")),
        ((pump - 10.0).abs() > 0.02, format!("current: {pump:.2} mA for 1 V instead of 10")),
        (equal > 1e-6, "current: the four resistors are not equal, so the current follows the load".into()),
    ]
    .into_iter()
    .filter_map(|(b, t)| b.then_some(t))
    .collect();
    // reference 50 ppm/K, two pairs of resistors of 25 ppm/K. 23 to 35 °C
    let mut warm = Worst::most();
    for r in b.table("bought").iter() {
        let range = (r.f("far_mm") - r.f("near_mm")) * 1000.0;
        warm.see(range * (50.0 + 25.0 + 25.0) * 1e-6 / r.f("drift_um_K"), &r["name"]);
    }
    vec![
        none("distance.output_scale", "Outputs whose scale differs from the one in the program", "outputs", &bad, 3)
            .basis("1 + R11 / R12 for 0 to 5 V, 1 / R17 for the current, parts.csv. The program counts on 1.75 and 10 mA/V")
            .note("What is left, 0.3 % at most, N22 measures with the order `hold` and folds into the table"),
        most("distance.output_warm", "Drift of the output with heat over the whole drift of the bought sensor", warm.value(), "x", 1.0)
            .worst(warm.at)
            .basis("REF3030 50 ppm/K and two pairs of resistors of 25 ppm/K at the end of the range, against bought.csv"),
    ]
}

/// Mirrors at 45 degrees of the design, 12.5 mm: do both ways of the light fit?
fn mirrors(d: &Design) -> Finding {
    let mut least = Worst::least();
    for r in board(d).table("use").iter().filter(|r| &r["use"] == "yes" && !r["front_to_mirror_mm"].is_empty()) {
        let o = Optics::read(d, &r["sensors"]);
        let (at, s) = (r.f("at_mm"), r.f("at_mm") - r.f("front_to_mirror_mm"));
        let (to1, to2) = (o.front + at - o.lens1_y, o.front + at - o.lens2.1);
        let apart = (o.lens2.0 - o.beam_x) * s / to2;
        let line = o.slit.1 * to1 / (o.lens1_y - o.led_y + o.drop) / 2.0;
        // across: beam to beam. Up and down: the mirror looks shorter by cos 45, and the line itself is long
        let across = (apart + o.stop1.0 / 2.0 * s / to1 + 0.2 + o.stop2 / 2.0 * s / to2) / 2.0;
        let up = line.max(o.stop1.1 / 2.0 * s / to1 + line * (1.0 - s / to1)).max(o.stop2 / 2.0 * s / to2 + line);
        let who = format!("{} {}", &r["machine"], &r["item"]);
        least.see(MIRROR - AIM - across, format!("{who}: across, {across:.1} of {MIRROR:.1} mm"));
        least.see(
            MIRROR * (PI / 4.0).cos() - AIM - up,
            format!("{who}: up, {up:.1} of {:.1} mm", MIRROR * (PI / 4.0).cos()),
        );
    }
    crate::judge::least("distance.mirror", "Room between the light and the edge of the mirror", least.value(), "mm", 0.0)
        .worst(least.at)
        .basis("rays from optics.csv, mirror 54-015: 12.5 mm round, 90 % of it used, at 45 degrees, placed to 0.5 mm")
        .note("The middle of the mirror has to stand between both beams, 2 to 3 mm beside the outgoing one, and the long side of the sensor along the axis of the mirror")
}

fn size(d: &Design) -> Vec<Finding> {
    let b = board(d);
    let shell = b.table("shell");
    let part = |n: &str| shell.iter().find(|r| &r["part"] == n).unwrap_or_else(|| panic!("no {n} in shell.csv"));
    let mut worst = Worst::most();
    for r in b.table("bought").iter() {
        let low = part(if &r["name"] == "ILD1220-10" || &r["name"] == "ILD1220-50" { "adapter" } else { "base" });
        let top = part("cover");
        let mine = [("x0", "x1", "long_mm"), ("y0", "y1", "wide_mm"), ("z0", "z1", "high_mm")];
        for (a, z, theirs) in mine {
            let long = top.f(z).max(low.f(z)) - top.f(a).min(low.f(a));
            worst.see(long - r.f(theirs), format!("{}: {long:.1} against {} mm", &r["name"], &r[theirs]));
        }
    }
    vec![
        most("distance.size", "How much the sensor is larger than the bought one", worst.value(), "mm", 0.0)
            .worst(worst.at)
            .basis("shell.csv against bought.csv")
            .note("Only for the three places of E-Metrology, which get an adapter, because the holes and the beam lie elsewhere. The four places of the first line have heads of their own. The housing sticks out by 3 mm at one end and stands 2.5 mm higher. Nothing stands there in the drawings, but the parts of the design are boxes"),
        missing("distance.beam_place", "Does the beam leave at the same place along the housing as in the HG-C1000?", "Panasonic HG-C1000, no drawing with this number was found", "The holes fit. The spot may land some mm beside the old one: measure one bought piece, then move the holder"),
    ]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = board(d).run();
    out.extend(lamp(d));
    out.extend(outputs(d));
    out.push(mirrors(d));
    out.extend(size(d));
    out
}

// --- in front of every place, with the real program ------------------------------------------------------------------------------

/// Real pieces of each variant.
const PIECES: u64 = 4;
/// Surfaces: matt white, milled aluminium (half of its light in a lobe of 15 degrees), nearly black.
const SURFACES: [(&str, f64, (f64, f64)); 3] =
    [("white", 0.85, (0.0, 20.0)), ("milled", 0.6, (0.5, 15.0)), ("dark", 0.08, (0.0, 20.0))];
/// Pictures in the mean while a surface slides past: about 0.4 s.
const SLIDE: usize = 100;

/// Worst values of one variant. The findings take the worst of all four.
struct Seen {
    lost: Vec<String>,
    error: Worst,
    spot: Worst,
    seconds: Worst,
    still: Worst,
    new: Worst,
    warm: Worst,
    colour: Worst,
    bright: Worst,
}

fn one(d: &Design, name: &str) -> Seen {
    let (use_, bought) = (board(d).table("use"), board(d).table("bought"));
    let old = bought.iter().find(|r| &r["as"] == name).unwrap_or_else(|| panic!("no {name} in bought.csv"));
    let o = Optics::read(d, name);
    let m = Worst::most;
    let mut out = Seen {
        lost: vec![],
        error: m(),
        spot: m(),
        seconds: m(),
        still: m(),
        new: m(),
        warm: m(),
        colour: m(),
        bright: m(),
    };
    let places: Vec<&Row> = use_.iter().filter(|r| &r["sensors"] == name && &r["use"] == "yes").collect();
    for k in 0..PIECES {
        let seed = 1000 + 17 * k;
        let mut dice = Dice::new(seed);
        let (f, b) = (rays::flaws(&mut dice), Bench::new(&mut dice));
        let who = format!("{name}, piece {}", k + 1);
        let Some((mut s, seconds)) = rays::calibrate(&o, f, &b, seed) else {
            out.lost.push(format!("{who}: no line at the calibration"));
            continue;
        };
        out.seconds.see(seconds, &who);
        let rough = |at: f64| Target { at, speckle: (1.0, seed), ..PAPER };
        for i in 0..25u64 {
            let at = o.near + (o.far - o.near) * (i as f64 + 0.5) / 25.0;
            let line = old.f("line_um");
            match (rays::read(&mut s, rough(at), 16), rays::fresh(&mut s, rough(at), 0, 16, seed + i)) {
                (Some(one), Some(many)) => {
                    out.spot.see(one.0.abs() / line, format!("{who} at {at:.1} mm: {:.1} um", one.0));
                    out.error.see(many.0.abs() / line, format!("{who} at {at:.1} mm: {:.1} um", many.0));
                }
                _ => out.lost.push(format!("{who}: nothing seen at {at:.1} mm")),
            }
        }
        for at in [o.near + 0.1 * o.half(), o.middle, o.far - 0.1 * o.half()] {
            let mut at_heat = |warm: f64| rays::read(&mut s, Target { warm, ..rough(at) }, 16).map(|r| r.0);
            match (at_heat(20.0), at_heat(35.0)) {
                (Some(a), Some(b)) => {
                    let text = format!("{who} at {at:.0} mm: {:.1} um from 20 to 35 °C", b - a);
                    out.warm.see((b - a).abs() / 15.0 / old.f("drift_um_K"), text);
                }
                _ => out.lost.push(format!("{who}: nothing seen at 20 or 35 °C")),
            }
        }
        for r in &places {
            at_place(&mut s, r, &who, old, seed, &mut out);
        }
    }
    out
}

fn at_place(s: &mut Sensor, r: &Row, who: &str, old: &Row, seed: u64, out: &mut Seen) {
    let place = format!("{} {}", &r["machine"], &r["item"]);
    let mirror = if r["front_to_mirror_mm"].is_empty() { 1.0 } else { 0.85 };
    let mut means = vec![];
    for (what, white, shine) in SURFACES {
        let t = Target { at: r.f("at_mm"), white, shine, mirror, tilt: (1.0, 1.0), speckle: (1.0, seed), ..PAPER };
        let lost = format!("{place}, {who}: nothing seen on {what}");
        let Some((_, quiet)) = rays::read(s, t, 200) else {
            out.lost.push(lost);
            continue;
        };
        out.still.see(2.0 * quiet / r.f("still_um"), format!("{place}, {what}: ±{:.2} um", 2.0 * quiet));
        // other light as much as the bought one bears, a tenth of it swings
        let lux = if old.f("lux") > 0.0 { old.f("lux") } else { 3000.0 };
        match rays::read(s, Target { lux: (lux, 0.1), ..t }, 200) {
            Some((_, n)) => out.bright.see(2.0 * n / r.f("still_um"), format!("{place}, {what}: ±{:.2} um", 2.0 * n)),
            None => out.lost.push(format!("{lost} in {lux} lx")),
        }
        let slide = if &r["read"] == "sliding" { SLIDE } else { 0 };
        let Some((mean, spread)) = rays::fresh(s, t, slide, 60, seed) else {
            out.lost.push(lost);
            continue;
        };
        out.new.see(2.0 * spread / r.f("new_um"), format!("{place}, {what}: ±{:.1} um", 2.0 * spread));
        means.push((mean, what));
    }
    let Some(white) = means.first().map(|m| m.0) else { return };
    for (mean, what) in &means[1..] {
        let text = format!("{place}, {who}: {:.0} um from white to {what}", mean - white);
        out.colour.see((mean - white).abs() / old.f("line_um"), text);
    }
}

pub fn light(d: &Design) -> Vec<Finding> {
    let all: Vec<Seen> = std::thread::scope(|s| {
        let running = VARIANTS.map(|v| s.spawn(move || one(d, v)));
        running.into_iter().map(|t| t.join().expect("a variant stopped")).collect()
    });
    let top = |f: &dyn Fn(&Seen) -> &Worst| {
        let mut w = Worst::most();
        all.iter().map(f).filter(|s| s.value().is_some()).for_each(|s| w.see(s.v, s.at.clone()));
        w
    };
    let lost: Vec<String> = all.iter().flat_map(|s| s.lost.clone()).collect();
    let each = |f: &dyn Fn(&Seen) -> &Worst| {
        let v = all.iter().zip(VARIANTS).map(|(s, n)| format!("{n} {:.2}", f(s).v));
        v.collect::<Vec<_>>().join(", ")
    };
    let ask = |id: &str, question: &str, f: &dyn Fn(&Seen) -> &Worst, basis: &str| {
        let w = top(f);
        most(&format!("distance_light.{id}"), question, w.value(), "x", 1.0).worst(w.at).basis(basis).note(each(f))
    };
    let seconds = top(&|s| &s.seconds);
    vec![
        none("distance_light.lost", "Places, surfaces and pieces where the sensor sees no line", "cases", &lost, 4).basis(
            "4 random pieces of each variant, calibrated over their wire with the program of the sensor, then 25 distances and all 13 places on 3 surfaces",
        ),
        ask("error", "Error after the calibration over the linearity of the bought sensor", &|s| &s.error,
            "rays, matt white, mean of 16 spots on it, target of N22 known to 3 um over 10 mm, against bought.csv"),
        ask("spot", "The same with one spot only: its speckle stays in the value", &|s| &s.spot,
            "worst of 100 single spots for each variant. The sheet of the bought one does not say how many spots its figure is a mean of"),
        ask("still", "Spread of the value at rest (95 %) over what the place needs", &|s| &s.still,
            "rays, noise of light, image chip (data sheet) and converter, mean of 12 pictures, against still_um in use.csv"),
        ask("bright", "The same with 3000 lx of other light, a tenth of it swinging", &|s| &s.bright,
            "the same with white light of 300 lm/W on the target"),
        ask("new", "Spread between new pieces of the work at the same distance (95 %) over what the place needs", &|s| &s.new,
            "speckle: size of the grains from wave and opening, softened by the size of the lamp (Goodman), against new_um in use.csv. Places marked sliding take the mean of 100 pictures"),
        ask("warm", "Drift from 20 to 35 °C over that of the bought sensor", &|s| &s.warm,
            "growth of board 14 ppm/K, plastic 65 ppm/K ±30 %, glass, less what the program takes off, against bought.csv"),
        ask("surface", "Shift from the white target of N22 to another surface, over the linearity of the bought sensor", &|s| &s.colour,
            "lobe of 15 degrees with half of the light on milled aluminium, tilt 1 degree. The table was made on white"),
        missing("distance_light.real", "Do real lenses, printed holders and surfaces behave like this?", "nothing has been built",
            &format!("Build one T30 first. Calculated time of a calibration: {:.0} s", seconds.v)),
    ]
}

/// `size`, `spot` and `surface` fail today, so no fault can show that they work. `eye_bare` has no table behind it.
pub fn faults() -> Vec<Fault> {
    const PARTS: &str = "../electronics/T1/parts.csv";
    const OPTICS: &str = "../electronics/T1/optics.csv";
    const USE: &str = "../electronics/T1/use.csv";
    const BOUGHT: &str = "../electronics/T1/bought.csv";
    let fault = |name, table, change: Change, notices| Fault { name, table, change: Edit::Rows(change), notices };
    let part = |kind: &'static str, what: &'static str| first(is("kind", kind), set("what", what));
    let place = |name: &'static str, value: &'static str| first(is("name", name), set("value", value));
    let mut all = sensor_board::faults("distance", "T1");
    all.extend([
        fault("lamp with 47 Ohm", PARTS, part("R56", "resistor 0805, 47 Ohm 1 %"), "distance.lamp_mA"),
        fault("the foil with the slit is missing", OPTICS, place("slit.wide", "4"), "distance.eye_normal"),
        fault("a slit of 0.6 mm", OPTICS, place("slit.wide", "0.6"), "distance.eye_fault"),
        fault(
            "82 kOhm in the amplifier",
            PARTS,
            part("P75K", "thin film resistor 0603, 82 kOhm 0.1 %"),
            "distance.output_scale",
        ),
        fault("a bought sensor that hardly drifts", BOUGHT, every(times("drift_um_K", 0.3)), "distance.output_warm"),
        fault(
            "a mirror far from the target",
            USE,
            first(is("front_to_mirror_mm", "17"), set("front_to_mirror_mm", "4")),
            "distance.mirror",
        ),
        fault(
            "second lens 1.5 mm beside its place",
            OPTICS,
            first(|r| &r["variant"] == "T30" && &r["name"] == "lens2.x", |r| r.set("value", r.f("value") + 1.5)),
            "distance_light.lost",
        ),
        fault("opening of the second lens of 1.5 mm", OPTICS, place("stop2.dia", "1.5"), "distance_light.new"),
        fault("bought sensors three times as straight", BOUGHT, every(times("line_um", 0.3)), "distance_light.error"),
        fault("bought sensors that hardly drift", BOUGHT, every(times("drift_um_K", 0.1)), "distance_light.warm"),
        fault("places that need a tenth of a micrometre", USE, every(set("still_um", "0.1")), "distance_light.still"),
    ]);
    all
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::judge::Status;

    fn not(found: &[Finding], s: Status) -> Vec<&str> {
        found.iter().filter(|f| f.status == s).map(|f| f.id.as_str()).collect()
    }

    #[test]
    fn what_fails_and_what_nobody_knows() {
        let mut found = run(&Design::here());
        found.extend(light(&Design::here()));
        found.iter().for_each(|f| println!("{}  {} | {}", f.line(), f.worst, f.note));
        assert_eq!(not(&found, Status::Fail), ["distance.size", "distance_light.spot", "distance_light.surface"]);
        assert_eq!(
            not(&found, Status::NoData),
            [
                "distance.oven_unknown",
                "distance.reels",
                "distance.eye_tested",
                "distance.beam_place",
                "distance_light.real"
            ]
        );
    }

    #[test]
    #[ignore = "prints the table of README.md"]
    fn every_place_for_people() {
        let d = Design::here();
        let bought = board(&d).table("bought");
        for r in board(&d).table("use").iter() {
            let old = bought.iter().find(|b| b["as"] == r["sensors"]).unwrap();
            let o = Optics::read(&d, &r["sensors"]);
            let m = Worst::most;
            let mut out = Seen {
                lost: vec![],
                error: m(),
                spot: m(),
                seconds: m(),
                still: m(),
                new: m(),
                warm: m(),
                colour: m(),
                bright: m(),
            };
            for k in 0..PIECES {
                let mut dice = Dice::new(1000 + 17 * k);
                let (f, b) = (rays::flaws(&mut dice), Bench::new(&mut dice));
                let (mut s, _) = rays::calibrate(&o, f, &b, 1000 + 17 * k).unwrap();
                at_place(&mut s, r, "", old, 1000 + 17 * k, &mut out);
            }
            println!(
                "| {} {} | {} at {} mm | {:.1} / {} | {:.1} / {} | {:.0} | {}",
                &r["machine"],
                &r["item"],
                &r["sensors"],
                &r["at_mm"],
                out.still.v * r.f("still_um"),
                &r["still_um"],
                out.new.v * r.f("new_um"),
                &r["new_um"],
                out.colour.v * old.f("line_um"),
                &r["read"]
            );
        }
    }
}
