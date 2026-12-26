//! The motors that the Assembler makes itself, calculated from the tables in design/Motors/inputs.

use std::f64::consts::PI;

use super::hybrid::{Hybrid, Shape, Turn};
use super::servo::Servo;
use super::steel;
use crate::table::{Design, Row};

pub const SPEEDS: [f64; 7] = [0.0, 300.0, 600.0, 1000.0, 1500.0, 2000.0, 2400.0];
pub const FAST: [f64; 7] = [0.0, 1000.0, 2000.0, 2500.0, 2750.0, 3000.0, 3300.0];
/// The small motor of pumps, fans and the grinder runs faster.
pub const QUICK: [f64; 7] = [0.0, 1000.0, 2400.0, 4000.0, 6000.0, 8000.0, 9000.0];
const ENAMEL: f64 = 0.055; // mm that the varnish adds to the diameter, grade 1 of IEC 60317
pub const LINER: f64 = 0.25; // mm of epoxy on the walls of the slots
const WARM: f64 = 90.0; // °C of the winding at which the curves are given
const COPPER: f64 = 8.96e-3; // g/mm³
const IRON: f64 = 7.65e-3;

/// What an unlucky motor of the series is like. Assumptions, to be replaced by the first measured motors.
#[derive(Clone, Copy, Debug)]
pub struct Build {
    pub gap: f64,   // mm more air
    pub br: f64,    // share of the magnet's strength
    pub edge: f64,  // times the iron loss, for edges cut by laser
    pub trust: f64, // share of the calculated torque
}

/// Usual build: laser-cut edges lose up to a quarter more, see the sources in design/Motors/README.md.
pub const USUAL: Build = Build { gap: 0.0, br: 1.0, edge: 1.25, trust: 1.0 };
/// One in many: wide gap, weak magnet, bad edges, and the model 10 % too good.
pub const UNLUCKY: Build = Build { gap: 0.015, br: 0.95, edge: 1.6, trust: 0.90 };

#[derive(Clone, Debug)]
pub struct Made {
    pub name: String,
    pub servo: bool,
    pub curve: Vec<(f64, f64)>,
    pub amps: f64,       // rms in a phase, for good
    pub nm_per_amp: f64, // rms
    pub ohm: f64,        // at 20 °C
    pub henry: f64,
    pub hold: f64, // Nm, with both phases at the rated current
    pub detent: f64,
    pub inertia: f64, // kg cm²
    pub iron_w: f64,  // W at 1,000 rpm
    pub brake: f64,
    pub fill: f64,    // share of the free half slot that wire with varnish takes
    pub bare: f64,    // share of the whole slot that is copper
    pub teeth_t: f64, // T, highest
    pub yoke_t: f64,
    pub length: f64, // mm, without brake
    pub half: f64,   // mm, half the width
    pub kg: f64,
    pub copper_g: f64,
    pub sheets: f64,
    pub weakest: f64, // T, left in the magnet at one and a half times the highest current
}

/// Free area of half a slot, mm², and the space in it that stays open for the needle is already taken off.
fn half_slot(r1: f64, r2: f64, slots: f64, tooth: f64, side_gap: f64) -> f64 {
    let deep = r2 - r1;
    (PI * (r2 * r2 - r1 * r1) / slots - tooth * deep) / 2.0 - LINER * (deep + 1.5) - side_gap / 2.0 * deep
}

fn wire_area(d: f64) -> f64 {
    PI / 4.0 * d * d
}

/// Turns that act one after the other, and their copper in mm². `parallel` coils share the current.
fn winding(r: &Row) -> (f64, f64) {
    (r.f("turns") / r.f("parallel"), wire_area(r.f("wire")) * r.f("parallel"))
}

pub fn hybrid_shape(r: &Row, b: Build) -> Shape {
    let f = |n: &str| r.f(n);
    let mm = |n: &str| r.f(n) * 1e-3;
    let gap = f("gap") + b.gap;
    let bore = f("rotor") + f("gap");
    let (r1, r2) = (bore + f("deep") + f("shoe"), f("half") - f("yoke"));
    let stack = f("units") * (2.0 * f("cap") + f("apart"));
    let side = half_slot(r1, r2, 8.0, f("pole"), f("side_gap"));
    let wide = side / (r2 - r1);
    let open = (45f64.to_radians() - (f("per_pole") - 1.0 + f("tooth_stator")) * 2.0 * PI / f("pairs")) * bore;
    Shape {
        pairs: f("pairs"),
        steel: &steel::SHEET,
        rotor: mm("rotor") - b.gap * 1e-3,
        gap: gap * 1e-3,
        tooth_r: f("tooth_rotor"),
        tooth_s: f("tooth_stator"),
        deep: mm("deep"),
        per_pole: f("per_pole"),
        cap: mm("cap"),
        apart: mm("apart"),
        solid: 0.96,
        magnet: mm("apart"),
        magnet_out: mm("magnet_out"),
        magnet_in: mm("magnet_in"),
        br: f("br") * b.br,
        units: f("units"),
        pole: mm("pole"),
        neck: (r2 - r1) * 1e-3,
        yoke: mm("yoke"),
        yoke_r: (f("half") - f("yoke") / 2.0) * 1e-3,
        stacking: 0.96,
        shoe: mm("shoe"),
        mouth: open * 1e-3,
        turns: winding(r).0,
        copper: winding(r).1 * 1e-6,
        turn: (2.0 * (stack + 2.0 * LINER) + 2.0 * (f("pole") + 2.0 * LINER) + PI * wide) * 1e-3,
    }
}

pub fn servo_shape(r: &Row, b: Build) -> Servo {
    let f = |n: &str| r.f(n);
    let mm = |n: &str| r.f(n) * 1e-3;
    let (r1, r2) = (f("bore") + f("tip"), f("half") - f("yoke"));
    let side = half_slot(r1, r2, f("slots"), f("tooth"), f("side_gap"));
    let turn = 2.0 * (f("stack") + 2.0 * LINER) + 2.0 * (f("tooth") + 2.0 * LINER) + PI * side / (r2 - r1);
    Servo {
        slots: f("slots"),
        poles: f("poles"),
        bore: (f("bore") + b.gap) * 1e-3,
        flat: mm("flat"),
        magnet: mm("magnet"),
        block: mm("block"),
        split: f("split"),
        br: f("br") * b.br,
        long: mm("stack") * 0.96,
        tooth: mm("tooth"),
        deep: (r2 - r1) * 1e-3,
        yoke: mm("yoke"),
        mouth: mm("mouth"),
        tip: mm("tip"),
        turns: winding(r).0,
        copper: winding(r).1 * 1e-6,
        turn: turn * 1e-3,
    }
}

/// kg cm² of a cylinder: mm, g/cm³.
fn cylinder(radius: f64, long: f64, density: f64) -> f64 {
    PI / 2.0 * (radius / 10.0).powi(4) * (long / 10.0) * density / 1000.0
}

/// Volts of the 48 V supply that reach the winding as a sine, peak: bridge, cables and dead time take 8 %.
pub const VOLTS: f64 = 44.0;

pub fn step(r: &Row, b: Build) -> (Made, Hybrid, Vec<Turn>) {
    let f = |n: &str| r.f(n);
    let h = Hybrid::new(hybrid_shape(r, b));
    let amps = f("rms_A");
    let map = h.map(amps * 2f64.sqrt());
    let ohm = h.ohm(WARM);
    let curve = SPEEDS.map(|n| (n, h.best(&map, n, VOLTS, ohm, b.edge).torque * b.trust)).to_vec();
    let s = &h.s;
    let stack = h.stack() * 1e3;
    let full = map
        .iter()
        .filter(|t| t.amps > amps * 1.4)
        .fold(Turn::default(), |a, t| if t.torque > a.torque { *t } else { a });
    let deep = s.neck * 1e3;
    let r1 = (s.rotor + s.gap + s.deep + s.shoe) * 1e3;
    let side = half_slot(r1, r1 + deep, 8.0, f("pole"), f("side_gap"));
    let copper_g = 8.0 * s.turns * s.turn * 1e3 * winding(r).1 * COPPER;
    let ring = (2.0 * f("half")).powi(2) * 0.97 - PI * (s.rotor * 1e3).powi(2);
    let slots = 8.0 * 2.0 * (side + LINER * (deep + 1.5) + f("side_gap") / 2.0 * deep);
    let steel_g = ((ring - slots) + PI * (f("rotor") - f("deep") * 0.6).powi(2)) * stack * 0.96 * IRON;
    let mut v = Hybrid::start();
    let top = h.state(0.0, [amps * 2f64.sqrt(), 0.0], &mut v);
    let made = Made {
        name: r["motor"].into(),
        servo: false,
        curve,
        amps,
        nm_per_amp: h.holding([amps, amps]) * b.trust / amps,
        ohm: h.ohm(20.0),
        henry: h.henry(),
        hold: h.holding([amps, amps]) * b.trust,
        detent: h.detent(),
        // the slots between the teeth take three fifths of the outer ring away
        inertia: cylinder(f("rotor") - f("deep") * 0.6, stack, 7.6) + cylinder(f("shaft") / 2.0, stack + 45.0, 7.9),
        iron_w: h.iron(&full, 1000.0, b.edge),
        brake: f("brake_Nm"),
        fill: f("turns") * (f("wire") + ENAMEL).powi(2) * PI / 4.0 / side,
        bare: 2.0 * s.turns * winding(r).1 / (PI * ((r1 + deep).powi(2) - r1 * r1) / 8.0 - f("pole") * deep),
        teeth_t: top.pole,
        yoke_t: top.yoke,
        length: stack + f("front") + f("back") + f("encoder"),
        half: f("half"),
        kg: (steel_g + copper_g + (2.0 * f("half")).powi(2) * (f("front") + f("back")) * 2.7e-3 * 0.8) / 1000.0,
        copper_g,
        sheets: (stack * 0.96 / 0.35).round(),
        weakest: f64::NAN,
    };
    (made, h, map)
}

pub fn servo(r: &Row, b: Build) -> (Made, Servo) {
    let f = |n: &str| r.f(n);
    let s = servo_shape(r, b);
    let speeds = match (&r["motor"], f("supply_V") > 40.0) {
        _ if !r["top_rpm"].is_empty() => [0.0, 0.2, 0.4, 0.6, 0.8, 0.9, 1.0].map(|q| (q * f("top_rpm")).round()),
        (_, true) => FAST,
        ("M36", _) => QUICK,
        _ => SPEEDS,
    };
    let one = |n: f64| (n, s.best(n, f("supply_V") * f("use"), f("peak_A"), WARM, b.edge).torque * b.trust);
    let (r1, r2) = (f("bore") + f("tip"), f("half") - f("yoke"));
    let side = half_slot(r1, r2, f("slots"), f("tooth"), f("side_gap"));
    let copper_g = f("slots") * s.turns * s.turn * 1e3 * s.copper * 1e6 * COPPER;
    let (tooth, yoke) = s.density();
    let slots = f("slots") * 2.0 * (side + LINER * (r2 - r1 + 1.5) + f("side_gap") / 2.0 * (r2 - r1));
    let steel = PI * f("half").powi(2) - PI * f("bore").powi(2) - slots + PI * f("flat").powi(2);
    let made = Made {
        name: r["motor"].into(),
        servo: true,
        curve: speeds.map(one).to_vec(),
        amps: f("rated_A") / 2f64.sqrt(),
        nm_per_amp: s.per_amp() * 2f64.sqrt() * b.trust,
        ohm: s.ohm(20.0),
        henry: s.henry(),
        hold: s.per_amp() * f("peak_A") * b.trust,
        detent: 0.0,
        inertia: cylinder(f("flat"), f("stack"), 7.5) + cylinder(f("shaft") / 2.0, 40.0, 7.9),
        iron_w: s.iron(1000.0, b.edge),
        brake: f("brake_Nm"),
        fill: f("turns") * (f("wire") + ENAMEL).powi(2) * PI / 4.0 / side,
        bare: 2.0 * s.turns * winding(r).1 / (PI * (r2 * r2 - r1 * r1) / f("slots") - f("tooth") * (r2 - r1)),
        teeth_t: tooth,
        yoke_t: yoke,
        length: f("stack") + f("front") + f("back") + f("encoder"),
        half: f("half"),
        kg: (steel * f("stack") * 0.96 * IRON
            + copper_g
            + (2.0 * f("half")).powi(2) * (f("front") + f("back")) * 2.7e-3 * 0.8)
            / 1000.0,
        copper_g,
        sheets: (f("stack") * 0.96 / 0.35).round(),
        weakest: s.weakest(1.5 * f("peak_A")),
    };
    (made, s)
}

/// All motors of the tables, each in its own thread.
pub fn all(d: &Design, b: Build) -> Vec<Made> {
    let (steps, magnets) = (d.rows("Motors/inputs/step_motors.csv"), d.rows("Motors/inputs/magnet_motors.csv"));
    std::thread::scope(|s| {
        let run: Vec<_> = steps.iter().map(|r| s.spawn(move || step(r, b).0)).collect();
        let mut out: Vec<Made> = run.into_iter().map(|t| t.join().expect("a motor stopped")).collect();
        out.extend(magnets.iter().map(|r| servo(r, b).0));
        out
    })
}
