//! The two fast motors of the motor cell: M60F turns the fans of the extractors and of the mill cell, M60S the spindle
//! of the mill. Is there enough air, torque and voltage, and do magnets, shaft and winding survive the speed?
//!
//! The fans are not calculated from their blades. They are a measured fan of the same proportions, scaled to another
//! size and speed with the laws of similar fans. design/Motors/proof/fan.csv holds the measured points.

use std::f64::consts::PI;

use super::beams::{Grid, Section};
use super::chatter::{feed, mills, press};
use crate::judge::{Finding, Worst, least, most, none, round};
use crate::magnetics::made::{UNLUCKY, servo_shape};
use crate::magnetics::servo::Servo;
use crate::table::{Design, Row, re};

const STEEL: (f64, f64, f64) = (206e9, 79e9, 7850.0);
const MAGNET: f64 = 7500.0; // kg/m³
const HOT: f64 = 110.0; // °C of the winding at which torque and voltage are judged

fn value(d: &Design, table: &str, name: &str) -> f64 {
    let rows = d.rows(table);
    rows.iter().find(|r| &r["name"] == name).unwrap_or_else(|| panic!("no value {name} in {table}")).f("value")
}

fn fast(d: &Design, name: &str) -> f64 {
    value(d, "Motors/inputs/fast.csv", name)
}

fn spindle(d: &Design, name: &str) -> f64 {
    value(d, "Mill/inputs/spindle.csv", name)
}

/// An unlucky motor of the table, with its row.
fn motor(d: &Design, name: &str) -> (Servo, Row) {
    let rows = d.rows("Motors/inputs/magnet_motors.csv");
    let r = rows.iter().find(|r| &r["motor"] == name).unwrap_or_else(|| panic!("no motor {name}"));
    (servo_shape(r, UNLUCKY), r.clone())
}

/// Amperes, share of the voltage, W in the copper and W in the steel of an unlucky motor with this torque at the shaft.
fn works(m: &(Servo, Row), rpm: f64, torque: f64) -> (f64, f64, f64, f64) {
    let (i, v, copper, iron) = m.0.at(rpm, torque / UNLUCKY.trust, HOT, UNLUCKY.edge);
    (i, v / (m.1.f("supply_V") * m.1.f("use") / 3f64.sqrt() * 0.95), copper, iron)
}

/// K/W from the middle of a cast winding to the stack. The coils lose their heat at the teeth and at the bottom.
fn winding(d: &Design, m: &(Servo, Row)) -> f64 {
    let s = &m.0;
    let bottom = 2.0 * PI * (s.bore + s.tip + s.deep) / s.slots - s.tooth;
    let middle = 2.0 * PI * (s.bore + s.tip + s.deep / 2.0) / s.slots - s.tooth;
    let area = s.slots * (2.0 * s.deep + bottom) * s.long;
    let thick = (middle - m.1.f("side_gap") * 1e-3) / 2.0;
    // heat made evenly in a layer that is cooled on one side: a third of the thickness on average
    (fast(d, "slot_liner_mm") * 1e-3 / fast(d, "liner_W_mK") + thick / 3.0 / fast(d, "resin_W_mK")) / area
}

// --- fans

/// Flow, pressure and power without size and speed, as the measured fan gives them. In order of the flow.
struct Fan {
    points: Vec<[f64; 3]>,
}

/// Flow and pressure of a wheel for a flow number and a pressure number of one: m³/s, Pa and W.
fn scale(wheel: f64, rpm: f64, density: f64) -> [f64; 3] {
    let u = PI * wheel * rpm / 60.0;
    let area = PI / 4.0 * wheel * wheel;
    let p = density / 2.0 * u * u;
    [area * u, p, p * area * u]
}

fn numbers(d: &Design, r: &Row) -> [f64; 3] {
    let s = scale(fast(d, "fan_wheel_mm") / 1000.0, r.f("rpm"), fast(d, "fan_density"));
    [r.f("flow_m3_h") / 3600.0 / s[0], r.f("static_Pa") / s[1], r.f("W_electric") / s[2]]
}

impl Fan {
    fn read(d: &Design) -> Fan {
        let rows = d.rows("Motors/proof/fan.csv");
        let mut points: Vec<[f64; 3]> = rows.iter().filter(|r| r.f("rpm") == 3000.0).map(|r| numbers(d, r)).collect();
        points.sort_by(|a, b| a[0].total_cmp(&b[0]));
        // the power at closed outlet is not in the table: as much as at the next point, a little too high
        points[0][2] = points[1][2];
        Fan { points }
    }

    /// Pressure and power number at a flow number.
    fn at(&self, flow: f64) -> (f64, f64) {
        let last = self.points.len() - 1;
        let i = self.points[1..last].iter().filter(|p| p[0] < flow).count();
        let (a, b) = (self.points[i], self.points[i + 1]);
        let q = (flow - a[0]) / (b[0] - a[0]);
        (a[1] + q * (b[1] - a[1]), a[2] + q * (b[2] - a[2]))
    }
}

/// Pa that hoses, bends and filters of a duty need, and the largest flow in m³/s.
fn needs(d: &Design, duty: &str) -> (f64, f64) {
    let (mut pa, mut flow) = (0.0, 0.0f64);
    for r in d.rows("Motors/inputs/air.csv").iter().filter(|r| &r["duty"] == duty) {
        let (q, pipe) = (r.f("flow_m3_h") / 3600.0, r.f("pipe_mm") / 1000.0);
        let v = q / (PI / 4.0 * pipe * pipe);
        let loss = fast(d, "hose_friction") * r.f("long_m") / pipe + fast(d, "bend") * r.f("bends") + r.f("more");
        pa += fast(d, "air_density") / 2.0 * v * v * loss + r.f("fixed_Pa");
        flow = flow.max(q);
    }
    (pa, flow)
}

fn fans(d: &Design) -> Vec<Finding> {
    let fan = Fan::read(d);
    let mut laws = Worst::most();
    for r in d.rows("Motors/proof/fan.csv").iter().filter(|r| r.f("rpm") != 3000.0 && r.f("static_Pa") > 0.0) {
        let n = numbers(d, r);
        let (p, w) = fan.at(n[0]);
        let what = format!("{} m³/h at {} rpm", &r["flow_m3_h"], &r["rpm"]);
        laws.see(100.0 * (p / n[1] - 1.0).abs(), format!("pressure, {what}"));
        laws.see(100.0 * (w / n[2] - 1.0).abs(), format!("power, {what}"));
    }
    let (mut air, mut torque, mut volts, mut heat, mut wheel) =
        (Worst::least(), Worst::least(), Worst::most(), Worst::most(), Worst::least());
    let mut told = vec![];
    for r in d.rows("Motors/inputs/fans.csv").iter() {
        let m = motor(d, &r["motor"]);
        let (rpm, size, duty) = (r.f("rpm"), r.f("wheel_mm") / 1000.0, &r["duty"]);
        let (pa, flow) = needs(d, duty);
        let s = scale(size, rpm, fast(d, "air_density"));
        let (p, w) = fan.at(flow / s[0]);
        air.see(p * s[1] / pa, format!("{duty}: {:.0} Pa against {pa:.0} Pa at {:.0} m³/h", p * s[1], flow * 3600.0));
        // as if the electric power of the measured fan came to its shaft without any loss
        let watt = w * s[2];
        let nm = watt / (rpm * PI / 30.0);
        let (amps, share, copper, iron) = works(&m, rpm, nm);
        torque.see(fast(d, "fan_drive_A") / amps, format!("{duty}: {nm:.2} Nm, {amps:.0} A"));
        volts.see(share, format!("{duty} at {rpm} rpm"));
        let warm = fast(d, "room_C") + (copper + iron) * fast(d, "fan_body_K_W") + copper * winding(d, &m);
        heat.see(warm, format!("{duty}: {copper:.0} W in the copper, {iron:.0} W in the steel"));
        told.push(format!("{duty} {watt:.0} W"));
        // a blade is a beam between the two discs of the wheel and carries its own weight
        let turn = rpm * PI / 30.0 * spindle(d, "overspeed");
        let long = size * fast(d, "blade_wide");
        let bend = 2700.0 * turn * turn * size / 2.0 * long * long / (2.0 * fast(d, "blade_mm") / 1000.0);
        let disc = 0.41 * 2700.0 * (turn * size / 2.0).powi(2) * 2.0; // the discs carry the blades too
        wheel.see(
            fast(d, "wheel_MPa") * 1e6 / (bend + disc),
            format!("{duty}, {:.0} m/s at the rim", turn * size / 2.0),
        );
    }
    vec![
        most("fast.fan_laws", "Measured points of a fan away from its points at 3,000 rpm, scaled by the laws of fans", laws.value(), "%", 5.0)
            .worst(laws.at)
            .basis("ebm-papst R3G190-RC05-15, 8 points with pressure at 1,800 to 3,420 rpm, Motors/proof/fan.csv")
            .note("The own wheels take over diameter ratio, width and number of blades. Their blades are of our own shape, so the first wheel must be measured"),
        least("fast.fan_air", "Pressure of the own fans over what hoses and filters need", air.value(), "x", 1.1)
            .worst(air.at)
            .basis("inputs/air.csv and fans.csv, measured fan scaled to size and speed"),
        least("fast.fan_torque", "Current of the drive over the current that an unlucky M60F needs", torque.value(), "x", 1.1)
            .worst(torque.at)
            .basis(format!("shaft takes {}", told.join(", ")))
            .note("Counted as if the measured fan had a motor without loss"),
        most("fast.fan_volts", "Share of the usable voltage at the speed of the fans", volts.value(), "x", 0.95)
            .worst(volts.at)
            .basis("48 V, of which the drive uses 78 %"),
        most("fast.fan_heat", "Winding of the fan motors for good at 40 °C", heat.value().map(|v| round(v, 1)), "°C", 130.0)
            .worst(heat.at)
            .basis("cast winding, motor on a plate that the air of the fan cools"),
        least("fast.fan_wheel", "Strength of the wheels over their stress at 1.2 times the speed", wheel.value(), "x", 3.0)
            .worst(wheel.at)
            .basis("blade as a beam between two discs, milled from EN AW-6082 T6"),
    ]
}

// --- spindle of the mill

/// Torque, speed and seconds of every cut that the programs of the mill cell make, and the part of the time that is
/// lost because the drive does not turn faster than cap.
fn cuts(d: &Design, cap: f64) -> (Vec<(f64, f64, f64)>, f64) {
    let p = |n: &str| value(d, "Mill/inputs/process.csv", n);
    let (metals, depths) = (d.rows("Mill/inputs/metals.csv"), d.rows("Mill/data/depths.csv"));
    let mills = mills(d);
    let (mut out, mut all, mut lost) = (vec![], 0.0, 0.0);
    for r in d.rows("Mill/data/loads.csv").iter() {
        let Some(t) = mills.iter().find(|t| t.id == r["cutter"]) else { continue };
        let m = metals.iter().find(|m| m["metal"] == r["metal"]).expect("a metal");
        let row = depths.iter().find(|q| q["cutter"] == r["cutter"] && q["metal"] == r["metal"]).expect("a depth");
        let rpm = row.f("rpm");
        let v = feed(t, m, rpm);
        let chip = v * 60.0 / rpm / t.flutes * t.lead.to_radians().sin();
        let want = press(m, 0.6 * chip) * 1e-9 * r.f("wide").max(0.02) * t.dia * r.f("deep") * v; // W
        let turn = rpm * PI / 30.0;
        // the programs slow down where the cut would take more than this
        let most = p("use") * p("spindle_W").min(p("spindle_Nm") * turn);
        let seconds = r.f("way_mm") / v * (want / most).max(1.0);
        let slow = (rpm / cap).max(1.0);
        all += seconds;
        lost += seconds * (slow - 1.0);
        out.push((want.min(most) / turn, rpm.min(cap), seconds * slow));
    }
    (out, lost / all)
}

/// Shaft on its bearings. parts: from, to, outside, inside in m. bearings: place and N/m.
fn shaft(parts: &[[f64; 4]], bearings: &[(f64, f64)]) -> Grid {
    let mut z: Vec<f64> = parts.iter().flat_map(|p| [p[0], p[1]]).chain(bearings.iter().map(|b| b.0)).collect();
    z.sort_by(f64::total_cmp);
    z.dedup_by(|a, b| (*a - *b).abs() < 1e-6);
    let mut g = Grid::new(z.iter().map(|z| [0.0, 0.0, *z]).collect());
    for i in 0..z.len() - 1 {
        let mid = (z[i] + z[i + 1]) / 2.0;
        let p = parts.iter().find(|p| p[0] <= mid && mid <= p[1]).expect("a shaft without a gap");
        g.beam(i, i + 1, &Section::round(STEEL, p[2], p[3]), [0.0, 1.0, 0.0]);
    }
    for (at, k) in bearings {
        let i = z.iter().position(|z| (z - at).abs() < 1e-6).unwrap();
        g.spring(None, i, g.at[i], [*k, *k, 1e9, 0.0, 0.0, 1e6]);
    }
    g
}

/// N/m across the spindle at a place in front of its nose.
fn stiff(g: &Grid, place: f64) -> f64 {
    let mut f = vec![0.0; g.size()];
    let p = [0.0, 0.0, place];
    g.load(0, p, 0, 1.0, &mut f);
    1.0 / g.moves(0, p, &g.solve(&f))[0]
}

/// N of one disc spring that is pressed together by s mm. Formula of Almen and Laszlo, DIN 2092.
fn disc(d: &Design, s: f64) -> f64 {
    let v = |n: &str| spindle(d, n);
    let (out, t, cone) = (v("spring_out"), v("spring_thick"), v("spring_cone"));
    let k = out / v("spring_in");
    let shape = ((k - 1.0) / k).powi(2) / ((k + 1.0) / (k - 1.0) - 2.0 / k.ln()) / PI;
    4.0 * 206_000.0 / (1.0 - 0.09) * t.powi(4) / (shape * out * out)
        * (s / t)
        * ((cone / t - s / t) * (cone / t - s / t / 2.0) + 1.0)
}

fn mill(d: &Design) -> Vec<Finding> {
    let v = |n: &str| spindle(d, n);
    let m = motor(d, "M60S");
    let top = m.1.f("top_rpm");
    let limit = fast(d, "drive_A");
    let cap = 60.0 * fast(d, "drive_Hz") / (m.0.poles / 2.0);
    let (cuts, lost) = cuts(d, cap);
    let (mut torque, mut volts, mut heat, mut power) = (Worst::least(), Worst::most(), Worst::most(), Worst::most());
    let (mut short, mut hours) = (0.0, 0.0);
    let cooling = |copper: f64, iron: f64| {
        fast(d, "water_C") + (copper + iron + v("bearing_W")) * fast(d, "water_K_W") + copper * winding(d, &m)
    };
    for (nm, rpm, seconds) in &cuts {
        let (amps, share, copper, iron) = works(&m, *rpm, *nm);
        let at = format!("{nm:.2} Nm at {rpm:.0} rpm, {amps:.0} A");
        torque.see(limit / amps, &at);
        volts.see(share, &at);
        heat.see(cooling(copper, iron), format!("{at}: {copper:.0} W in the copper, {iron:.0} W in the steel"));
        let shaft = nm * rpm * PI / 30.0;
        let watt = (shaft + copper + iron + v("bearing_W")) / fast(d, "drive_eff");
        power.see(watt, format!("{watt:.0} W for {shaft:.0} W at the cutter"));
        hours += seconds;
        if watt > fast(d, "supply_W") {
            short += seconds;
        }
    }
    // the fastest cutters need little torque, but the voltage must be there
    volts.see(works(&m, cap, 0.05).1, format!("no load at {cap:.0} rpm"));
    let mean = (cuts.iter().map(|c| c.0 * c.0 * c.2).sum::<f64>() / hours).sqrt();

    // magnets: flat blocks on eight flats, glued and wound round with glass fibre
    let s = &m.0;
    let turn = top * PI / 30.0 * v("overspeed");
    let pull = MAGNET * s.magnet * turn * turn * (s.flat - s.magnet / 2.0); // N/m² on the glue
    let band = m.1.f("band") * 1e-3;
    let hoop = pull * s.split * s.poles * s.block / (2.0 * PI) / band + 2000.0 * (turn * s.corner()).powi(2);

    let rows = d.rows("Mill/inputs/spindle_shaft.csv");
    let parts: Vec<[f64; 4]> = rows.iter().map(|r| ["from", "to", "outer", "inner"].map(|k| r.f(k) / 1000.0)).collect();
    let (front, rear) = (v("front_N_m"), v("rear_N_m"));
    let own = shaft(
        &parts,
        &[
            (v("front_1") / 1e3, front),
            (v("front_2") / 1e3, front),
            (v("front_3") / 1e3, front),
            (v("rear") / 1e3, rear),
        ],
    );
    // the shaft that chatter.rs counts on: 32 mm outside, 10 mm inside, rear bearings 180 mm behind the nose
    let counted = shaft(&[[0.0, 0.18, 0.032, 0.010]], &[(0.014, front), (0.034, front), (0.18, rear)]);
    let mut soft = Worst::least();
    for place in [0.0, -0.03, -0.06, -0.11] {
        let (a, b) = (stiff(&own, place), stiff(&counted, place));
        let at = format!("{:.0} mm before the nose: {:.0} against {:.0} N/µm", -1000.0 * place, a / 1e6, b / 1e6);
        soft.see(a / b, at);
    }
    let mut spun = own;
    let node = |g: &Grid, z: f64| {
        (0..g.at.len()).min_by(|a, b| (g.at[*a][2] - z).abs().total_cmp(&(g.at[*b][2] - z).abs())).unwrap()
    };
    let blocks = MAGNET * s.magnet * s.block * s.long * s.split * s.poles;
    let under = rows.iter().find(|r| r["what"].contains("magnets")).expect("the flats of the magnets");
    for z in [under.f("from") / 1e3, under.f("to") / 1e3] {
        let n = node(&spun, z);
        spun.mass(n, [0.0, 0.0, z], blocks / 2.0, [0.02, 0.02, 0.02]);
    }
    spun.mass(0, [0.0, 0.0, -0.02], 0.25, [0.03, 0.03, 0.06]); // holder and cutter
    let n = spun.at.len() - 1;
    let end = spun.at[n];
    spun.mass(n, end, 0.2, [0.02, 0.02, 0.05]); // springs, nut, drawbar
    let first = spun.modes()[0].0 * 30.0 / PI;

    let (set, open) = (v("spring_set"), v("spring_set") + v("open_mm") / v("springs"));
    let press = v("pistons") * v("piston_mm2") * v("air_MPa");
    let ndm = top * (35.0 + 62.0) / 2.0;
    vec![
        least(
            "fast.spindle_torque",
            "Current of the drive over the current of an unlucky M60S in the hardest cut",
            torque.value(),
            "x",
            1.05,
        )
        .worst(torque.at)
        .basis("every cut of Mill/data/loads.csv with the pressures of metals.csv, field of the motor from made.rs"),
        most(
            "fast.spindle_volts",
            "Share of the usable voltage that the spindle motor needs",
            volts.value(),
            "x",
            0.98,
        )
        .worst(volts.at)
        .basis("48 V supply, 10 % less at the motor")
        .note("The maker of the drive recommends 700 Hz at most, which is 21,000 rpm"),
        most(
            "fast.spindle_slow",
            "Time that the programs lose because the drive ends at 21,000 rpm and not at 24,000",
            100.0 * lost,
            "%",
            1.0,
        )
        .worst(format!("{cap:.0} rpm at {:.0} Hz", fast(d, "drive_Hz")))
        .basis(
            "Mill/data/loads.csv and depths.csv. The feed falls with the speed, so each tooth cuts as much as before",
        ),
        most(
            "fast.spindle_heat",
            "Winding of the spindle motor if the hardest cut never ended",
            heat.value().map(|v| round(v, 1)),
            "°C",
            130.0,
        )
        .worst(heat.at)
        .basis("water of 50 °C round the stack, winding cast in filled epoxy")
        .note(format!("The programs need {mean:.2} Nm on average, as root of the mean square")),
        most(
            "fast.spindle_power",
            "Cutting time in which the programs want more power than the supply gives",
            100.0 * short / hours,
            "%",
            0.1,
        )
        .worst(power.at)
        .basis("every cut of Mill/data/loads.csv, supply of 1,512 W without a fan")
        .note("In these moments the drive holds its limit and the cutter turns a little slower"),
        least(
            "fast.spindle_glue",
            "Strength of the glue over the pull of the magnets at 1.2 times the top speed",
            v("glue_MPa") * 1e6 / pull,
            "x",
            2.0,
        )
        .worst(format!("{:.1} N/mm² at {:.0} rpm", pull / 1e6, turn * 30.0 / PI))
        .basis("weight of a block on its circle, glue alone"),
        least(
            "fast.spindle_band",
            "Strength of the band of glass fibre if no glue held",
            v("band_MPa") * 1e6 / hoop,
            "x",
            2.0,
        )
        .worst(format!("{:.0} N/mm² in a band of {:.1} mm", hoop / 1e6, band * 1000.0))
        .basis("thin ring under pressure from inside"),
        least(
            "fast.spindle_critical",
            "First speed at which the shaft swings over the top speed",
            first / top,
            "x",
            1.5,
        )
        .worst(format!("{first:.0} rpm"))
        .basis("beams on springs with holder, magnets and drawbar. Without gyroscopic effect"),
        least(
            "fast.spindle_stiff",
            "Stiffness of the own shaft over the one that the plan of the mill counts on",
            soft.value(),
            "x",
            0.9,
        )
        .worst(soft.at)
        .basis("Mill/inputs/spindle_shaft.csv on three front bearings, against 32 mm on two in chatter.rs")
        .note("The plan of the mill holds even if everything is 15 % softer, see chatter.bad_day"),
        most(
            "fast.spindle_bearings",
            "Speed of the front bearings over what grease allows",
            ndm / v("bearing_ndm"),
            "x",
            1.0,
        )
        .worst(format!("7007 with ceramic balls, {ndm:.0} mm/min"))
        .basis("mean diameter times 24,000 rpm, limit from a data sheet less a quarter for three bearings in a row"),
        least(
            "fast.spindle_grip",
            "Pull of the disc springs on the tool holder over the pull it needs",
            disc(d, set) / v("pull_N"),
            "x",
            1.1,
        )
        .worst(format!("{:.0} N", disc(d, set)))
        .basis("DIN 2092, 28 x 14.2 x 1.5"),
        least(
            "fast.spindle_release",
            "Force of the air pistons over the springs when the tool comes out",
            press / disc(d, open),
            "x",
            1.3,
        )
        .worst(format!("{press:.0} N against {:.0} N", disc(d, open)))
        .basis("two pistons at 6 bar"),
        most(
            "fast.spindle_springs",
            "Way of the disc springs with the tool out, share of their free cone",
            open / v("spring_cone"),
            "x",
            0.75,
        )
        .basis("up to three quarters they last for millions of tool changes, DIN 2093"),
    ]
}

/// Every bought thing that names a motor is replaced, or a line says why it is not.
fn hidden(d: &Design) -> Finding {
    let names = re(
        r"(?i)\b(motors?|servo|stepper|gearmotor|spindle|fans?|pumps?|extractor|compressor|suction unit|cooler|fridge|blower|used mill|used lathe|used band saw|first used|second used|third used|printer|forklift|hoist|welder|actuator|gripper)\b",
    );
    let (own, known) = (d.rows("Motors/inputs/replaces.csv"), d.rows("Motors/inputs/hidden.csv"));
    let mut bad = vec![];
    let mut seen = 0;
    let mut look = |list: &str, name: &str, what: &str| {
        let text = format!("{name} {what}");
        if !names.is_match(&text) {
            return;
        }
        seen += 1;
        let made = |r: &Row| {
            let short = r["bought"].split_whitespace().next().unwrap_or("-");
            &r["made"] == name
                || (!r["price_line"].is_empty() && name.starts_with(&r["price_line"]))
                || (short.len() > 3 && text.contains(&r["bought"]))
        };
        let told = |r: &Row| re(&format!("(?i){}", &r["match"])).is_match(&text);
        if !own.iter().any(made) && !known.iter().any(told) {
            bad.push(format!("{list}: {name}"));
        }
    };
    for r in d.rows("data/cost_lines.csv").iter() {
        look("cost_lines.csv", &r["name"], &r["what"]);
    }
    for r in d.rows("inputs/kits_to_buy.csv").iter() {
        look("kits_to_buy.csv", &r["item"], "");
    }
    for cell in ["Motors", "Mill", "Lathe", "Gauge", "Axis", "Lift", "Linear", "Extractor"] {
        for r in d.rows(&format!("{cell}/data/parts.csv")).iter().filter(|r| &r["make"] == "buy") {
            look(&format!("{cell}/parts.csv"), &r["material"], "");
        }
    }
    let count = |answer: &str| known.iter().filter(|r| &r["answer"] == answer).map(|r| r.f("motors")).sum::<f64>();
    none("fast.none_hidden", "Bought things with a motor inside that no list of own motors names", "things", &bad, 5)
        .basis(format!("{seen} names in the buying lists, Motors/inputs/replaces.csv and hidden.csv"))
        .note(format!(
            "{} motors stay inside bought things beside the line: a supply and a fridge. The tools of the workshop are not counted",
            count("stays")
        ))
}

pub fn run(d: &Design) -> Vec<Finding> {
    let mut out = fans(d);
    out.extend(mill(d));
    out.push(hidden(d));
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_disc_spring_pushes_as_the_standard_says() {
        // DIN 2093: 28 x 14.2 x 1.5 gives about 2,840 N at three quarters of its cone
        let f = disc(&Design::here(), 0.75 * 0.65);
        assert!((2700.0..3000.0).contains(&f), "{f}");
    }

    #[test]
    fn the_measured_fan_gives_its_own_points_back() {
        let d = Design::here();
        let fan = Fan::read(&d);
        let s = scale(0.190, 3000.0, 1.15);
        let (p, w) = fan.at(405.0 / 3600.0 / s[0]);
        assert!((p * s[1] - 261.0).abs() < 0.5 && (w * s[2] - 69.0).abs() < 0.5);
    }

    #[test]
    fn a_shaft_on_two_springs_gives_way_like_a_lever() {
        // thick shaft, force in the middle between two bearings: both springs share it
        let g = shaft(&[[0.0, 0.1, 0.1, 0.0]], &[(0.0, 1e6), (0.1, 1e6)]);
        assert!((stiff(&g, 0.05) / 2e6 - 1.0).abs() < 0.01);
    }
}
