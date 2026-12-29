//! The board D4, a drive for four step motors that the factory makes itself: does it do the work of the bought drive?
//!
//! The firmware runs in a simulation of motor, bridge and supply (physics/stepper.rs) with the loads of the real axes. Heat, short circuits
//! and voltages are in step_board.rs. Nothing of this board has been built.

use std::f64::consts::{SQRT_2, TAU};

use crate::judge::{Finding, Worst, missing, most, none};
use crate::physics::Case;
use crate::physics::motors::Motor;
use crate::physics::stepper::{PERIOD, Rig, Stepper};
use crate::physics::values::Dice;
use crate::table::{Design, found, num};
use step_drive::motor::{GUARDS, Guards, Motor as Drive, Sense, Setting};

const CYCLE: f64 = 0.004;

/// What the sheets of the motors do not say here: inductance of a winding, H. Usual values of motors of this size and resistance, assumed.
pub(super) fn henry(kind: &str) -> f64 {
    match kind {
        "CS-42" => 2.1e-3,
        "CS-42S" => 3.0e-3,
        "CS-42P" => 4.5e-3,
        "CS-57" | "CS-57S" => 1.8e-3,
        _ => 1.7e-3,
    }
}

/// Largest current that the control program sets, mA (design/Control/ethercat.py), and whether the motor has an encoder.
pub(super) fn setting(kind: &str) -> (u32, bool) {
    match kind {
        "CS-42" => (2500, true),
        "CS-42S" => (2200, true),
        "CS-42P" => (1000, true),
        "CS-57" => (5000, true),
        "CS-57S" => (5600, true), // the press of N07
        "CS-20H" => (600, false),
        _ => panic!("no setting for {kind}"),
    }
}

/// One step motor of the factory with its load and its hardest move.
#[derive(Clone, Debug)]
pub(super) struct Axis {
    pub m: Motor,
    pub rpm: f64,
    /// Sharpest acceleration, rad/s2.
    alpha: f64,
    /// Nm at the motor while it works, from data/axes.csv, and the speed at that time.
    pub work: f64,
    pub work_rpm: f64,
    stroke: f64,
    pub guards: Guards,
}

/// What protects load and board, from the table. The firmware has the same numbers (core/src/motor.rs), see step_drive.guards.
pub(super) fn guards(d: &Design) -> Guards {
    let rows = d.rows("../electronics/D4/guards.csv");
    let get = |name: &str| rows.iter().find(|r| &r["name"] == name).map_or(f32::NAN, |r| r.f("value") as f32);
    Guards {
        proof: get("proof"),
        astray: get("astray"),
        calm: get("calm"),
        hum: get("hum"),
        soft: get("soft"),
        most: get("most"),
        sure: get("sure"),
    }
}

/// Play of a brake with permanent magnet or spring, degrees at the motor. No maker of these motors gives a figure. Those of other small servo
/// motors say 0.01 to 0.8, assumed.
const PLAY: f64 = 0.5;

impl Axis {
    /// Torque of one ampere across the rotor. The sheet gives the holding torque with both windings at the rated current.
    pub fn k(&self) -> f64 {
        self.m.rated_still / (SQRT_2 * self.m.amps)
    }

    /// Stiffness of the belt, Nm/rad at the motor. A belt of 10 mm with glass cords takes 100 kN for strain 1 (assumed, the makers give
    /// 100 to 250). A long belt is softest with the carriage in the middle. A short one has two sides of 150 mm on a wheel of 19 mm.
    fn belt(&self) -> f64 {
        const C: f64 = 1.0e5;
        if self.m.turns {
            2.0 * C / 0.15 * 0.0095f64.powi(2)
        } else {
            4.0 * C / (self.stroke / 1000.0 + 0.2) * self.m.per_rad.powi(2)
        }
    }

    fn stepper(&self) -> Stepper {
        let m = &self.m;
        Stepper {
            k: self.k(),
            ohm: m.ohm,
            henry: henry(&m.kind),
            j: m.j,
            weight: m.weight,
            drag: m.drag + m.loss * m.weight,
            detent: 0.04 * m.rated_still, // usual share, assumed
            brake: m.brake,
            play: PLAY.to_radians(),
            ..Stepper::default()
        }
    }
}

/// All step motors, a gang only once.
pub(super) fn axes(d: &Design) -> Vec<Axis> {
    let table = d.rows("data/axes.csv");
    let stops = d.rows("Electrical/stopping.csv");
    let guards = guards(d);
    let mut out: Vec<Axis> = vec![];
    for m in Case::new(d, "likely", &[]).motors().all.into_iter().filter(|m| !m.servo) {
        let r = table.iter().find(|r| r["axis"] == m.axis).expect("the axis of a motor");
        let rpm = r.f("motor_rpm").max(1.0);
        let w = rpm * TAU / 60.0;
        let by_table = (r.f("peak_Nm") - r.f("torque_Nm")) / m.j;
        let by_stop = stops.iter().find(|s| s["axis"] == m.axis).map_or(0.0, |s| w / s.f("stop_s").max(0.05));
        let alpha = by_table.max(by_stop).max(2.0 * w);
        // "5 kN at 5 mm/s over the last 3 mm": the force comes at a lower speed than the way there
        let work_rpm =
            found(r"at ([\d.]+) mm/s over", &r["note"]).map_or(rpm, |v| num(&v) / 1000.0 / m.per_rad * 60.0 / TAU);
        out.push(Axis { rpm, alpha, work: r.f("torque_Nm"), work_rpm, stroke: r.f("stroke"), guards, m });
    }
    out
}

/// The control program's law of a move: 10 u3 - 15 u4 + 6 u5. Largest speed 1.875 of the mean, sharpest acceleration 5.77 way / time2.
struct Move {
    way: f64,
    time: f64,
}

impl Move {
    fn new(speed: f64, alpha: f64) -> Move {
        let time = (5.7735 / 1.875 * speed / alpha).max(0.1);
        Move { way: speed * time / 1.875, time }
    }
    fn at(&self, t: f64) -> f64 {
        let u = (t / self.time).clamp(0.0, 1.0);
        self.way * u.powi(3) * (10.0 - 15.0 * u + 6.0 * u * u)
    }
}

/// What happens at a start: the time until each motor is enabled, NaN if it never is, and the furthest that it turns until then, rad.
struct Begun {
    ready: [f64; 4],
    moved: [f64; 4],
    /// Brakes that let go of their rotor.
    let_go: [bool; 4],
}

/// Settings as the control program sends them, then power on and enable.
fn start(axes: &[&Axis], change: impl Fn(&mut Rig)) -> (Rig, Begun) {
    let mut rig = Rig::new(std::array::from_fn(|k| {
        axes.get(k).map_or(Stepper { wired: false, ..Stepper::default() }, |a| a.stepper())
    }));
    for (k, a) in axes.iter().enumerate() {
        let (ma, coded) = setting(&a.m.kind);
        rig.order(k, 0x2301, if coded { 2 } else { 1 }, 2);
        rig.order(k, 0x2303, ma, 2);
        rig.order(k, 0x230D, 2000, 2);
        rig.order(k, 0x2403, (a.m.brake > 0.0) as u32, 2);
        rig.board.axis[k].motor.guards = a.guards;
        if !coded {
            rig.motors[k].pulled = Some(0);
        }
    }
    change(&mut rig);
    rig.wait(0.02);
    let begun = enable(&mut rig, axes.len());
    (rig, begun)
}

/// Works the control word as the control program does.
fn enable(rig: &mut Rig, n: usize) -> Begun {
    let (from, mut ready) = (rig.t, [f64::NAN; 4]);
    let (places, mut moved) = (rig.motors.each_ref().map(|m| m.q), [0.0f64; 4]);
    let mut let_go = [false; 4];
    let given_up = |rig: &Rig| rig.t > from + 0.1 && (0..n).all(|k| rig.status(k).0 & 0x6F == 0x08);
    while rig.t < from + 3.0 && ready[..n].iter().any(|t| t.is_nan()) && !given_up(rig) {
        for k in 0..n {
            let (status, place, _) = rig.status(k);
            rig.words[k] = match status & 0x6F {
                0x21 => 7,
                0x23 | 0x27 => 15,
                0x08 => 0,
                _ => 6,
            };
            if status & 0x6F == 0x27 {
                if ready[k].is_nan() {
                    ready[k] = rig.t - from;
                }
            } else {
                rig.targets[k] = place as f64;
            }
        }
        for _ in 0..(CYCLE / PERIOD).round() as usize {
            rig.period();
            for k in 0..n {
                moved[k] = moved[k].max((rig.motors[k].q - places[k]).abs());
                let_go[k] |= rig.motors[k].brake > 0.0 && rig.motors[k].grip < 0.5;
            }
        }
    }
    Begun { ready, moved, let_go }
}

#[derive(Clone, Debug)]
struct Run {
    axis: String,
    kind: String,
    ready: f64,
    /// Furthest from the ordered curve, and at rest, in turns of the motor and in mm or degrees.
    lag: f64,
    lag_mm: f64,
    rest_mm: f64,
    amps: f64,
    error: u16,
}

/// Four axes on one board make their hardest move forth and back at the same time.
fn race(axes: &[&Axis], change: impl Fn(&mut Rig)) -> (Vec<Run>, Rig) {
    let (mut rig, Begun { ready, .. }) = start(axes, change);
    let moves: Vec<Move> = axes.iter().map(|a| Move::new(a.rpm * TAU / 60.0, a.alpha)).collect();
    let longest = moves.iter().map(|m| m.time).fold(0.0, f64::max);
    let zero = rig.targets;
    let per = 4000.0 / TAU;
    let mut out: Vec<Run> = (axes.iter().enumerate())
        .map(|(k, a)| Run {
            axis: a.m.axis.clone(),
            kind: a.m.kind.clone(),
            ready: ready[k],
            lag: 0.0,
            lag_mm: 0.0,
            rest_mm: 0.0,
            amps: 0.0,
            error: 0,
        })
        .collect();
    let begin = rig.t;
    // without an encoder nobody knows the angle: it counts from where the motor stands now
    let from: Vec<f64> = (axes.iter().enumerate())
        .map(|(k, a)| if setting(&a.m.kind).1 { zero[k] - rig.motors[k].start as f64 } else { rig.motors[k].q * per })
        .collect();
    let curve = |m: &Move, t: f64| if t < m.time + 0.2 { m.at(t) } else { m.way - m.at(t - m.time - 0.2) };
    for m in &mut rig.motors {
        m.most = 0.0;
    }
    while rig.t < begin + 2.0 * longest + 0.4 {
        for (k, m) in moves.iter().enumerate() {
            rig.targets[k] = zero[k] + curve(m, rig.t - begin) * per;
        }
        for _ in 0..(CYCLE / PERIOD).round() as usize {
            rig.period();
            for (k, a) in axes.iter().enumerate() {
                // a target is reached one cycle after it was sent
                let t = rig.t - begin - CYCLE;
                let here = (rig.motors[k].q * per - from[k] - 0.5) / per;
                let off = (here - if t > 0.0 { curve(&moves[k], t) } else { 0.0 }).abs();
                let r = &mut out[k];
                r.lag = r.lag.max(off / TAU);
                r.lag_mm = r.lag_mm.max(a.m.mm(off));
                if t > 2.0 * moves[k].time + 0.3 {
                    r.rest_mm = r.rest_mm.max(a.m.mm(off));
                }
            }
        }
    }
    for (k, r) in out.iter_mut().enumerate() {
        r.amps = rig.motors[k].most;
        r.error = rig.status(k).2;
    }
    (out, rig)
}

/// The axes that are hardest in one respect or another: torque, power, speed, inertia, weight.
fn hardest(all: &[Axis]) -> Vec<&Axis> {
    let mut out: Vec<&Axis> = vec![];
    type Measure = fn(&Axis) -> f64;
    let measures: [(usize, Measure); 7] = [
        (5, |a| a.work / a.k() / a.m.amps),
        (6, |a| a.work * a.rpm),
        (4, |a| if a.m.kind == "CS-42" { a.work * a.rpm } else { 0.0 }),
        (4, |a| a.rpm * a.m.j),
        (3, |a| a.m.j / a.m.amps / a.k()),
        (5, |a| a.m.weight / a.k()),
        (2, |a| (a.m.kind == "CS-20H") as u8 as f64),
    ];
    for (n, by) in measures {
        let mut s: Vec<&Axis> = all.iter().filter(|a| by(a) > 0.0).collect();
        s.sort_by(|a, b| by(b).total_cmp(&by(a)).then(a.m.name.cmp(&b.m.name)));
        s.dedup_by_key(|a| a.m.axis.clone());
        for a in s.into_iter().take(n) {
            if !out.iter().any(|o| o.m.axis == a.m.axis) {
                out.push(a);
            }
        }
    }
    out
}

const SIM: &str = "time simulation in steps of 5 us: L di/dt = u - R i - K w, J dw/dt = K i - load (physics/stepper.rs), with the firmware of the board in the loop. The inductances of the motors are assumed: 1.7 to 4.5 mH";

/// Runs jobs side by side, a few at a time, and keeps their order.
fn side_by_side<T: Send, R: Send>(jobs: Vec<T>, work: impl Fn(T) -> R + Sync) -> Vec<R> {
    let mut out = vec![];
    let mut jobs = jobs.into_iter().peekable();
    while jobs.peek().is_some() {
        let some: Vec<T> = jobs.by_ref().take(4).collect();
        out.extend(std::thread::scope(|s| {
            let work = &work;
            let all: Vec<_> = some.into_iter().map(|j| s.spawn(move || work(j))).collect();
            all.into_iter().map(|t| t.join().expect("a simulation stopped")).collect::<Vec<R>>()
        }));
    }
    out
}

fn fours<'a>(axes: &[&'a Axis]) -> Vec<Vec<&'a Axis>> {
    axes.chunks(4).map(<[&Axis]>::to_vec).collect()
}

/// Inertia of the rotor alone, kg m2, from the row of the motor.
fn rotor(d: &Design, kind: &str) -> f64 {
    d.rows("../physics/motors.csv").iter().find(|r| &r["motor"] == kind).map_or(0.0, |r| r.f("rotor_kgcm2") * 1e-4)
}

/// Lets the load hang on a spring, as a long belt does.
fn soften(rig: &mut Rig, springs: &[(f64, f64)]) {
    for (m, (r, stiff)) in rig.motors.iter_mut().zip(springs) {
        let load = m.j - r;
        if load > 1e-6 {
            m.j = *r;
            m.load = [m.q, 0.0];
            m.spring = Some([load, *stiff, 2.0 * 0.03 * (load * stiff).sqrt()]); // 3 % damping, assumed
        }
    }
}

/// The axes whose load is heaviest against the rotor and hangs on a belt.
fn soft<'a>(d: &Design, all: &'a [Axis]) -> Vec<&'a Axis> {
    let mut s: Vec<&Axis> = all.iter().filter(|a| a.m.gearing.contains("belt") && setting(&a.m.kind).1).collect();
    s.sort_by(|a, b| (b.m.j / rotor(d, &b.m.kind)).total_cmp(&(a.m.j / rotor(d, &a.m.kind))));
    s.dedup_by_key(|a| a.m.axis.clone());
    s.into_iter().take(12).collect()
}

/// Races on belts: stiffness, place of the rotor in periods, axes. Gives the largest lag, the faults, and the largest current at rest after the
/// move as a share of the set current. Last the time that an axis takes to get ready when its belt is as stiff as calculated, or stiffer.
fn belts(d: &Design, jobs: Vec<(f64, f64, Vec<&Axis>)>) -> (Worst, Vec<String>, Worst, Worst) {
    let (mut sway, mut hum, mut ready) = (Worst::most(), Worst::most(), Worst::most());
    let mut shaken: Vec<String> = vec![];
    for (f, p, (runs, mut rig)) in side_by_side(jobs, |(f, p, four)| {
        let springs: Vec<(f64, f64)> = four.iter().map(|a| (rotor(d, &a.m.kind), f * a.belt())).collect();
        let runs = race(&four, |r| {
            r.motors.iter_mut().for_each(|m| m.q += p * TAU / 50.0);
            soften(r, &springs);
        });
        (f, p, runs)
    }) {
        // the moves are over. The control needs 0.15 s to notice a hum and to get softer. What still flows then holds the load, or it hums
        rig.wait(0.3);
        rig.motors.iter_mut().for_each(|m| m.most = 0.0);
        rig.wait(0.05);
        for (k, r) in runs.iter().enumerate() {
            let at = format!("{}, stiffness x {f}, {p} periods further", r.axis);
            sway.see(r.lag_mm, at.as_str());
            if r.error != 0 || r.ready.is_nan() {
                shaken.push(format!("{}, stiffness x {f}: {:04X}h", r.axis, r.error));
            } else {
                hum.see(rig.motors[k].most * 1000.0 / setting(&r.kind).0 as f64, at.as_str());
                if f >= 1.0 {
                    ready.see(r.ready, at);
                }
            }
        }
    }
    (sway, shaken, hum, ready)
}

fn moves(d: &Design, all: &[Axis]) -> Vec<Finding> {
    let hard = hardest(all);
    let mut lag = Worst::most();
    let mut rest = Worst::most();
    let mut ready = Worst::most();
    let mut amps = Worst::most();
    let mut bus = Worst::most();
    let mut faults: Vec<String> = vec![];
    let mut blind = Worst::most();
    for (runs, rig) in side_by_side(fours(&hard), |four| race(&four, |_| ())) {
        for r in runs {
            lag.see(r.lag_mm, &r.axis);
            rest.see(r.rest_mm, &r.axis);
            ready.see(if r.ready.is_nan() { 99.0 } else { r.ready }, &r.axis);
            amps.see(r.amps, &r.axis);
            if !setting(&r.kind).1 {
                blind.see(r.lag * 200.0, format!("{} {}", r.axis, r.kind));
            }
            if r.error != 0 {
                faults.push(format!("{} {:04X}h", r.axis, r.error));
            }
        }
        bus.see(rig.feed.most, "all four motors slow down together");
    }
    // loads behind a belt
    let soft = soft(d, all);
    // where the rotor stands at the start decides how well the drive learns its motor. The two softest belts start from 8 places of a period
    let ways = [(0.5, 8), (1.0, 8), (2.0, 1), (4.0, 1)];
    let jobs: Vec<(f64, f64, Vec<&Axis>)> = (ways.iter())
        .flat_map(|&(f, n)| (0..n).map(move |k| (f, k as f64 / 8.0)))
        .flat_map(|(f, p)| fours(&soft).into_iter().map(move |v| (f, p, v)))
        .collect();
    let (sway, shaken, hum, _) = belts(d, jobs);
    vec![
        most(
            "step_drive.lag",
            "Largest distance between an axis and its ordered curve in the hardest moves of the factory",
            lag.value(),
            "mm or deg",
            1.5,
        )
        .worst(lag.at.clone())
        .basis(format!("{SIM}. Limit: FOLLOW of Control/runtime.py")),
        most("step_drive.rest", "Distance from the target 0.1 s after a move", rest.value(), "mm or deg", 0.2)
            .worst(rest.at.clone())
            .basis(format!("{SIM}. Limit: four times INPOS of Control/runtime.py")),
        most(
            "step_drive.ready",
            "Time from the order to switch on until a motor holds its axis and knows its field",
            ready.value(),
            "s",
            2.0,
        )
        .worst(ready.at.clone())
        .basis(format!("{SIM}. Limit: Control/bench.py waits 2 s")),
        most(
            "step_drive.amps",
            "Largest current in the hardest moves, against the current at which the firmware switches off",
            amps.value(),
            "A",
            6.2,
        )
        .worst(amps.at.clone())
        .basis(SIM),
        most(
            "step_drive.open_loop",
            "Motor without an encoder (NEMA 8, 0.6 A) in its hardest move: furthest from its curve",
            blind.value(),
            "steps",
            1.0,
        )
        .worst(blind.at.clone())
        .basis(format!(
            "{SIM}. Limit: a step motor falls out of its field at 2 steps of 1.8 degrees, half of that is allowed"
        )),
        none("step_drive.faults", "Axes that stop with a fault in their hardest move", "axes", &faults, 6).basis(SIM),
        most(
            "step_drive.belt_lag",
            "Largest distance from the curve when the load hangs on a springy belt",
            sway.value(),
            "mm or deg",
            1.5,
        )
        .worst(sway.at.clone())
        .basis(format!(
            "{SIM}. Stiffness: 0.5, 1, 2 and 4 times that of a belt of 10 mm with 100 kN for strain 1, assumed"
        )),
        none("step_drive.belt_faults", "Axes with a springy belt that stop with a fault", "cases", &shaken, 6)
            .basis(SIM),
        most(
            "step_drive.belt_hum",
            "Largest current 0.3 s after the move of an axis on a springy belt, share of its set current",
            hum.value(),
            "",
            0.5,
        )
        .worst(hum.at.clone())
        .basis(format!("{SIM}. Limit: half of the current heats the motor with a quarter of its power, assumed")),
        most(
            "step_drive.bus_stop",
            "Highest supply voltage at the board while four motors slow down",
            bus.value(),
            "V",
            60.0,
        )
        .worst(bus.at.clone())
        .basis(format!(
            "{SIM}, 220 uF on the board, braking resistor of 22 ohm. Limit: the firmware switches off at 60 V"
        )),
    ]
}

/// Places of the rotor when it starts, in periods from the field that pulls first. At 0.5 it stands exactly opposite, and there it is close.
const PLACES: [f64; 18] = [
    0.0, 0.083, 0.167, 0.25, 0.333, 0.417, 0.44, 0.47, 0.485, 0.5, 0.515, 0.53, 0.56, 0.583, 0.667, 0.75, 0.833, 0.917,
];

/// The axes that hang start from this many places more, spread evenly.
const BETWEEN: usize = 100;

/// Its weight would pull the axis down if nothing held it.
fn hangs(a: &Axis) -> bool {
    a.m.weight > a.m.drag && setting(&a.m.kind).1
}

/// The hardest axes and all that hang start from each of these places. Which do not get ready, and how far does a hanging one go down?
fn places(all: &[Axis]) -> Vec<Finding> {
    let mut some = hardest(all);
    some.retain(|a| setting(&a.m.kind).1);
    for a in all.iter().filter(|a| hangs(a)) {
        if !some.iter().any(|o| o.m.axis == a.m.axis) {
            some.push(a);
        }
    }
    let count = some.len();
    let heavy: Vec<&Axis> = some.iter().filter(|a| hangs(a)).copied().collect();
    let between = (0..BETWEEN).map(|k| (k as f64 + 0.37) / BETWEEN as f64);
    let jobs: Vec<(f64, Vec<&Axis>)> = (PLACES.iter().flat_map(|p| fours(&some).into_iter().map(move |v| (*p, v))))
        .chain(between.flat_map(|p| fours(&heavy).into_iter().map(move |v| (p, v))))
        .collect();
    let (mut bad, mut n) = (vec![], 0);
    let mut drop = Worst::most();
    for found in side_by_side(jobs, |(p, four)| {
        let from = ((p - 0.25) * TAU - Stepper::default().skew) / 50.0; // the first field stands at -0.25 periods
        let (rig, begun) = start(&four, |r| {
            for m in &mut r.motors {
                (m.q, m.load[0]) = (from, from);
            }
        });
        let each = four.iter().enumerate().map(|(k, a)| {
            let way = if hangs(a) { a.m.mm(begun.moved[k]) } else { 0.0 };
            (a.m.axis.clone(), p, begun.ready[k].is_nan(), rig.status(k).2, way)
        });
        each.collect::<Vec<_>>()
    }) {
        for (axis, p, never, error, way) in found {
            n += 1;
            drop.see(way, format!("{axis}, {p} periods"));
            if never || error != 0 {
                bad.push(format!("{axis} {error:04X}h at {p}"));
            }
        }
    }
    vec![
        none(
            "step_drive.any_place",
            "Starts that fail when the rotor stands anywhere in its period, also opposite to the field",
            "starts",
            &bad,
            6,
        )
        .basis(SIM)
        .note(format!(
            "{n} starts: {count} axes, the hardest and all that hang, at {} places, and the {} that hang at {BETWEEN} more",
            PLACES.len(),
            heavy.len()
        )),
        most(
            "step_drive.start_drop",
            "How far a hanging axis moves at most while its motor looks for the field",
            drop.value(),
            "mm",
            1.5,
        )
        .worst(drop.at.clone())
        .basis(format!("{SIM}. Limit: FOLLOW of Control/runtime.py")),
    ]
}

/// What can be wrong between encoder and board when a hanging axis is switched on.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Wires {
    PlugOut,
    /// One wire is broken, or the two wires of a pair touch.
    HalfDead,
    /// The encoders of the motors of this board are in each other's plugs.
    Crossed,
    /// The plug comes out while the drive is off, after a good start.
    OutLater,
}

/// Each axis that hangs, one after the other from the same table row on.
fn hanging(all: &[Axis]) -> Vec<&Axis> {
    let mut out: Vec<&Axis> = vec![];
    for a in all.iter().filter(|a| hangs(a)) {
        if !out.iter().any(|o| o.m.axis == a.m.axis) {
            out.push(a);
        }
    }
    out
}

/// Puts all rotors at a place, in periods from the field at angle 0, one a little further than the other.
fn put(rig: &mut Rig, p: f64) {
    for (k, m) in rig.motors.iter_mut().enumerate() {
        m.q = (p + 0.13 * k as f64) * TAU / 50.0;
        m.load[0] = m.q;
    }
}

/// Hanging axes whose encoder does not tell the truth. The brake may not open.
fn blind(all: &[Axis]) -> Vec<Finding> {
    let heavy = hanging(all);
    let faults = [Wires::PlugOut, Wires::HalfDead, Wires::Crossed, Wires::OutLater];
    let jobs: Vec<(Wires, usize, f64, Vec<&Axis>)> = (faults.iter())
        .flat_map(|w| (0..10).flat_map(|p| [0.3, 1.0].map(|play| (*w, p, play))))
        // three on a board: the first two see a motor that stands still, the third one a motor that proves at the same time
        .flat_map(|(w, p, play)| heavy.chunks(3).map(move |v| (w, p, play, v.to_vec())).collect::<Vec<_>>())
        .collect();
    let mut drop = Worst::most();
    let (mut bad, mut n) = (vec![], 0);
    for found in side_by_side(jobs, |(w, p, play, four)| {
        let k = four.len();
        let (mut rig, mut begun) = start(&four, |r| {
            put(r, (p as f64 + 0.3) / 10.0);
            for m in &mut r.motors {
                m.play = play.to_radians();
                match w {
                    Wires::PlugOut => m.pulled = Some(m.count()),
                    Wires::HalfDead => m.half = true,
                    _ => {}
                }
            }
            if w == Wires::Crossed {
                r.encoder = std::array::from_fn(|n| if n < k { (n + 1) % k } else { n });
            }
        });
        let mut good = true;
        if w == Wires::OutLater {
            good = begun.ready[..k].iter().all(|t| t.is_finite());
            rig.words = [6; 4];
            rig.wait(0.3);
            for m in &mut rig.motors {
                m.pulled = Some(m.count());
            }
            begun = enable(&mut rig, k);
        }
        rig.wait(0.1);
        let each = four.iter().enumerate().map(|(k, a)| {
            let way = a.m.mm(begun.moved[k]);
            let right = good && begun.ready[k].is_nan() && !begun.let_go[k] && rig.status(k).2 == 0x7305;
            (format!("{}, {w:?}, {p}, play {play}", a.m.axis), way, right)
        });
        each.collect::<Vec<_>>()
    }) {
        for (at, way, right) in found {
            n += 1;
            drop.see(way, at.as_str());
            if !right {
                bad.push(at);
            }
        }
    }
    vec![
        most(
            "step_drive.blind_drop",
            "Encoder that does not count its own motor: how far a hanging axis moves before the drive refuses it",
            drop.value(),
            "mm",
            1.5,
        )
        .worst(drop.at.clone())
        .basis(format!("{SIM}. The brake has play of 0.3 or 1 degree, assumed. Limit: FOLLOW of Control/runtime.py")),
        none(
            "step_drive.blind_start",
            "Such starts in which a brake opens, or that do not end with the fault for the encoder",
            "starts",
            &bad,
            6,
        )
        .basis(SIM)
        .note(format!("{n} starts: plug out, one signal dead, encoders crossed, plug pulled between two starts")),
    ]
}

/// Two motors with crossed encoders are pushed about at the same moment. How often does the proof take the other rotor for its own?
///
/// The other rotor goes at least 2 counts every 12 to 28 ms, forth or back. In most cases a weight brings it back. That is what the pushes of the
/// other motor do. Only the program of the drive runs here, and it sees nothing but these counts.
fn chance(d: &Design, proofs: usize) -> Finding {
    let set = Setting { peak: 5.0, open: false, counts: 4000, brake: true };
    let guards = guards(d);
    let passed: usize = side_by_side((0..40).collect(), |part: u64| {
        let mut dice = Dice::new(part + 1);
        let one = |dice: &mut Dice| {
            let mut m = Drive::default();
            (m.guards, m.dice) = (guards, (dice.roll() * 4e9) as u32);
            m.look(&Sense::default());
            let falls = dice.roll();
            let (mut count, mut rest, mut next, mut back) = (0i32, 0i32, 0u32, u32::MAX);
            for t in 0..50_000u32 {
                if t == back {
                    count = rest;
                }
                if t == next {
                    if dice.roll() < 0.75 {
                        let way = if dice.roll() < 0.5 { 1 } else { -1 } * dice.between(2.0, 12.0) as i32;
                        count = rest + way;
                        if dice.roll() < falls {
                            back = t + dice.between(60.0, 200.0) as u32;
                        } else {
                            rest = count;
                        }
                        if rest.abs() > 15 {
                            rest = 0;
                        }
                    }
                    next = t + dice.between(300.0, 700.0) as u32;
                }
                m.fast(&Sense { count, bus: 48.0, turn: true, ..Sense::default() }, &set);
                match m.proving() {
                    (_, true) => {}
                    _ => return m.trouble.is_none(),
                }
            }
            false
        };
        (0..proofs / 40).filter(|_| one(&mut dice)).count()
    })
    .into_iter()
    .sum();
    most(
        "step_drive.chance",
        "Proofs in 40,000 that take the encoder of another motor for the own one while both motors are pushed",
        passed as f64,
        "proofs",
        1.0,
    )
    .basis("the program of the drive with random movements of the other rotor (Monte Carlo). Limit: 1, because a heavy axis falls then")
    .note("needs encoders in the wrong plugs. Motors 1 and 3 of a board, 2 and 4, and motors of different boards can be pushed at the same time")
}

/// The brakes of the motors that we buy are not measured. Hanging axes have to start with any play and strength, and a second time too.
fn brakes(all: &[Axis]) -> Vec<Finding> {
    let heavy = hanging(all);
    let kinds = [(0.2, 1.0), (0.3, 0.7), (1.0, 0.7), (1.0, 1.4), (2.0, 1.0)];
    let jobs: Vec<(f64, f64, usize, Vec<&Axis>)> = (kinds.iter())
        .flat_map(|(play, hold)| (0..6).map(move |p| (*play, *hold, p)))
        .flat_map(|(play, hold, p)| fours(&heavy).into_iter().map(move |v| (play, hold, p, v)))
        .collect();
    let (mut bad, mut n) = (vec![], 0);
    let mut drop = Worst::most();
    for found in side_by_side(jobs, |(play, hold, p, four)| {
        let k = four.len();
        let (mut rig, first) = start(&four, |r| {
            put(r, (p as f64 + 0.3) / 6.0);
            for m in &mut r.motors {
                (m.play, m.brake) = (play.to_radians(), hold * m.brake);
            }
        });
        rig.words = [6; 4];
        rig.wait(0.3);
        let second = enable(&mut rig, k);
        let each = four.iter().enumerate().map(|(k, a)| {
            let way = a.m.mm(first.moved[k].max(second.moved[k]));
            let error = rig.status(k).2;
            let good = first.ready[k].is_finite() && second.ready[k].is_finite() && error == 0;
            (format!("{} play {play}, {hold} of its torque, {p}: {error:04X}h", a.m.axis), way, good)
        });
        each.collect::<Vec<_>>()
    }) {
        for (at, way, good) in found {
            n += 1;
            drop.see(way, at.as_str());
            if !good || way > 1.5 {
                bad.push(format!("{at}, {way:.2} mm"));
            }
        }
    }
    vec![
        none(
            "step_drive.any_brake",
            "Hanging axes that do not start twice or move by more than 1.5 mm, with brakes of 0.2 to 2 degrees of play and 0.7 to 1.4 of their torque",
            "starts",
            &bad,
            6,
        )
        .basis(SIM)
        .note(format!(
            "{n} times two starts, furthest {:.2} mm. A brake without play lets no axis start, which is safe",
            drop.value().unwrap_or(0.0)
        )),
    ]
}

/// Four equal axes that brake at the same moment give back more than the braking resistor takes.
fn supply(all: &[Axis], groups: &[(&str, u64)], soft: Option<f32>) -> (Vec<(f64, String)>, Vec<String>) {
    let jobs: Vec<(&Axis, u64)> =
        groups.iter().filter_map(|(n, g)| Some((all.iter().find(|a| a.m.axis == *n)?, *g))).collect();
    let (mut high, mut bad) = (vec![], vec![]);
    for (a, g, (runs, rig)) in side_by_side(jobs, |(a, g)| {
        let runs = race(&[a; 4], |r| {
            let mut dice = Dice::new(g + 1);
            // a capacitor that has lost a fifth, and a supply at 50 V
            (r.feed.farad, r.feed.set, r.feed.volts, r.feed.most) = (0.8 * r.feed.farad, 50.0, 50.0, 50.0);
            if let Some(v) = soft {
                r.board.axis.iter_mut().for_each(|a| a.motor.guards.soft = v);
            }
            for m in &mut r.motors {
                m.q = dice.roll() * TAU / 50.0;
                m.load[0] = m.q;
                m.skew = dice.roll() * TAU;
                m.start = (dice.roll() * 10_000.0) as i64;
            }
        });
        (a, g, runs)
    }) {
        high.push((rig.feed.most, format!("{} four times, group {g}", a.m.axis)));
        for r in runs.iter().filter(|r| r.error != 0 || r.lag_mm > 1.5) {
            bad.push(format!("{} group {g}: {:04X}h, {:.2}", r.axis, r.error, r.lag_mm));
        }
    }
    high.sort_by(|a, b| b.0.total_cmp(&a.0));
    (high, bad)
}

/// Axes that push harder at the end of their way: 1.5 times this torque on the last 3 mm, both of N07 on one board.
fn push(all: &[Axis]) -> Option<Finding> {
    let four: Vec<&Axis> = all.iter().filter(|a| a.work > 0.0 && a.work_rpm < a.rpm).take(4).collect();
    if four.is_empty() {
        return None;
    }
    let (mut rig, begun) = start(&four, |_| {});
    let (zero, per) = (rig.targets, 4000.0 / TAU);
    let from = rig.motors.each_ref().map(|m| m.q);
    for (k, a) in four.iter().enumerate() {
        rig.motors[k].from = from[k] + TAU;
        rig.motors[k].press = 1.5 * a.work - rig.motors[k].drag;
        rig.motors[k].most = 0.0;
    }
    let mut late = Worst::most();
    let begin = rig.t;
    // one turn without force, then 3 mm with it
    let ways: Vec<f64> = four.iter().map(|a| TAU + 3.0 / a.m.mm(1.0)).collect();
    let speeds: Vec<f64> = four.iter().map(|a| a.work_rpm * TAU / 60.0).collect();
    let end = ways.iter().zip(&speeds).map(|(w, v)| w / v).fold(0.0, f64::max);
    while rig.t < begin + end {
        for k in 0..four.len() {
            rig.targets[k] = zero[k] + ((rig.t - begin) * speeds[k]).min(ways[k]) * per;
        }
        rig.wait(CYCLE);
        for (k, a) in four.iter().enumerate() {
            let way = ((rig.t - begin - CYCLE).max(0.0) * speeds[k]).min(ways[k]);
            late.see(a.m.mm((rig.motors[k].q - from[k] - way).abs()), a.m.axis.as_str());
        }
    }
    let bad: Vec<String> = (four.iter().enumerate())
        .filter(|(k, _)| begun.ready[*k].is_nan() || rig.status(*k).2 != 0)
        .map(|(k, a)| format!("{}: {:04X}h", a.m.axis, rig.status(k).2))
        .collect();
    let amps = rig.motors.iter().map(|m| m.most).fold(0.0, f64::max);
    Some(
        most(
            "step_drive.press",
            "Press that needs 1.5 times the calculated force over its last 3 mm: how far it stays behind",
            if bad.is_empty() { late.value() } else { Some(99.0) },
            "mm",
            1.5,
        )
        .worst(if bad.is_empty() { late.at.clone() } else { bad.join(", ") })
        .basis(format!("{SIM}. Limit: FOLLOW of Control/runtime.py"))
        .note(format!("{end:.1} s, at most {amps:.2} A in one winding. The amplifiers see 6.4 A, the firmware switches off at 6.2 A")),
    )
}

/// The motor finds its field from any place, with any motor of the spread of the sheets, and with fast or slow drivers.
fn spread(all: &[Axis]) -> Vec<Finding> {
    let pick = |kind: &str, heavy: bool| {
        let mut s: Vec<&Axis> = all.iter().filter(|a| a.m.kind == kind).collect();
        s.sort_by(|a, b| a.m.j.total_cmp(&b.m.j));
        if heavy { s.last().copied() } else { s.first().copied() }
    };
    let some: Vec<&Axis> =
        [("CS-42", false), ("CS-42", true), ("CS-42S", true), ("CS-42P", true), ("CS-57", true), ("CS-57S", false)]
            .iter()
            .filter_map(|(k, h)| pick(k, *h))
            .collect();
    let mut jobs = vec![];
    for a in &some {
        for n in 0..3 {
            jobs.push((*a, n, 1.0, 0.58e-6));
        }
        for (l, dead) in [(0.6, 0.4e-6), (1.5, 0.8e-6)] {
            jobs.push((*a, 0, l, dead));
        }
    }
    let (mut bad, mut n) = (vec![], 0);
    let mut lag = Worst::most();
    for (a, runs) in side_by_side(jobs, |(a, n, l, dead)| {
        let runs = race(&[a; 4], |r| {
            for (k, m) in r.motors.iter_mut().enumerate() {
                m.q = (0.13 + 1.31 * (4 * n + k) as f64) / 50.0;
                m.load[0] = m.q;
                m.skew = 0.7 * k as f64;
                m.start = 977 * (4 * n + k) as i64 - 3000;
                m.henry *= l;
                m.dead = dead;
            }
        });
        (a, runs.0)
    }) {
        for r in runs {
            n += 1;
            lag.see(r.lag_mm, &r.axis);
            if r.error != 0 || r.ready.is_nan() || r.lag_mm > 1.5 {
                bad.push(format!("{} {:04X}h {:.2} mm", a.m.axis, r.error, r.lag_mm));
            }
        }
    }
    vec![
        none("step_drive.any_start", "Starts that fail: 12 places of the rotor, inductance 0.6 to 1.5 of the assumed one, dead time 0.4 to 0.8 us", "starts", &bad, 6)
            .basis(SIM)
            .note(format!("{n} starts, each with the hardest move after it. Largest lag {:.2} mm or deg", lag.value().unwrap_or(0.0))),
    ]
}

/// What goes wrong one day.
fn trouble(all: &[Axis]) -> Vec<Finding> {
    let get = |fits: &dyn Fn(&Axis) -> bool, by: &dyn Fn(&Axis) -> f64, n: usize| {
        let mut s: Vec<&Axis> = all.iter().filter(|a| fits(a)).collect();
        s.sort_by(|a, b| by(b).total_cmp(&by(a)));
        s.dedup_by_key(|a| a.m.axis.clone());
        s.truncate(n);
        s
    };
    let coded = |a: &Axis| setting(&a.m.kind).1;
    let mut out = vec![];
    // a shaft is held fast while the program goes on
    let four = get(&|a| coded(a) && a.m.kind == "CS-42", &|a| a.rpm, 4);
    let (mut rig, _) = start(&four, |_| ());
    rig.motors[0].blocked = true;
    let zero = rig.targets;
    let begin = rig.t;
    let speed = 4000.0; // counts/s: 60 rpm, as in step 9 of Papers/step_drive_test.csv
    let (mut off, mut hot) = (None, 0.0f64);
    while rig.t < begin + 1.5 {
        for k in 0..4 {
            rig.targets[k] = zero[k] + speed * (rig.t - begin);
        }
        rig.wait(CYCLE);
        hot = hot.max(rig.motors[0].i[0].hypot(rig.motors[0].i[1]));
        if off.is_none() && rig.status(0).2 != 0 {
            off = Some((speed * (rig.t - begin) / 4000.0, rig.status(0).2));
        }
    }
    let others = (1..4).filter(|k| rig.status(*k).0 & 0x6F != 0x27).count();
    out.push(
        most(
            "step_drive.blocked",
            "Shaft held fast: the lag at which the drive stops this axis",
            off.map(|o| o.0),
            "turns",
            0.55,
        )
        .worst(format!(
            "fault {:04X}h, {hot:.1} A until then, {others} of the other axes stopped",
            off.map_or(0, |o| o.1)
        ))
        .basis(format!("{SIM}. Limit: half a turn, Papers/step_drive_test.csv step 9, and one cycle at 60 rpm")),
    );
    // the cable of the encoder comes off at full speed
    let fast = get(&|a| coded(a) && !a.m.turns, &|a| a.m.mm(a.rpm), 4);
    let runs = side_by_side(fast.clone(), |a| {
        let (mut rig, _) = start(&[a], |_| ());
        let (zero, begin, v) = (rig.targets[0], rig.t, a.rpm / 60.0 * 4000.0);
        let m = Move::new(a.rpm * TAU / 60.0, a.alpha);
        let t1 = 0.5 * m.time;
        while rig.t < begin + t1 {
            rig.targets[0] = zero + m.at(rig.t - begin) / TAU * 4000.0;
            rig.wait(CYCLE);
        }
        rig.motors[0].pulled = Some(rig.motors[0].count());
        let from = rig.motors[0].q;
        let (at, cut) = (rig.targets[0], rig.t);
        let mut peak = 0.0f64;
        while rig.t < cut + 1.0 {
            if rig.status(0).2 == 0 {
                rig.targets[0] = at + v * (rig.t - cut);
            }
            rig.wait(CYCLE);
            peak = peak.max(rig.motors[0].w.abs() / a.rpm / TAU * 60.0);
        }
        (a.m.axis.clone(), a.m.mm((rig.motors[0].q - from).abs()), rig.status(0).2, peak)
    });
    let mut far = Worst::most();
    for (axis, mm, error, peak) in &runs {
        far.see(
            if *error == 0 { 1e3 } else { *mm },
            format!("{axis}: fault {error:04X}h, {peak:.2} of the full speed"),
        );
    }
    out.push(
        most(
            "step_drive.encoder_out",
            "Cable of the encoder comes off at full speed: the way until the axis stands",
            far.value(),
            "mm",
            100.0,
        )
        .worst(far.at.clone())
        .basis(format!(
            "{SIM}. Limit: half a turn of lag at the fastest belt, 50 mm, and the way to roll out, assumed"
        )),
    );
    // wrong wires
    let one = four[0];
    let wrong = |change: fn(&mut Stepper)| {
        let mut rig = start(&[one], |r| {
            change(&mut r.motors[0]);
            let q = r.motors[0].q;
            r.motors[0].load[0] = q;
        })
        .0;
        rig.wait(0.1);
        (rig.status(0).2, (rig.motors[0].q - Stepper::default().q).abs() / TAU, rig.motors[0].w.abs())
    };
    // every axis with a brake, and the fastest four. The brake lets a rotor that stands opposite to the field turn before anybody knows it
    let mut coded_axes = four.clone();
    for a in all.iter().filter(|a| coded(a) && a.m.brake > 0.0) {
        if !coded_axes.iter().any(|o| o.m.axis == a.m.axis) {
            coded_axes.push(a);
        }
    }
    let jobs: Vec<(usize, Vec<&Axis>)> =
        (0..4).flat_map(|p| fours(&coded_axes).into_iter().map(move |v| (p, v))).collect();
    let mut turned = Worst::most();
    let mut n = 0;
    for found in side_by_side(jobs, |(p, four)| {
        let (mut rig, begun) = start(&four, |r| {
            put(r, (p as f64 + 0.3) / 4.0);
            r.motors.iter_mut().for_each(|m| m.counts = -4000.0);
        });
        let from = rig.motors.each_ref().map(|m| m.q);
        rig.wait(0.15);
        let each = four.iter().enumerate().map(|(k, a)| {
            let way = (begun.moved[k] + (rig.motors[k].q - from[k]).abs()) / TAU;
            let (error, w) = (rig.status(k).2, rig.motors[k].w.abs());
            let good = error == 0x7305 && w < 1.0 && begun.ready[k].is_nan();
            (format!("{} at {p}, fault {error:04X}h", a.m.axis), if good { way } else { 99.0 })
        });
        each.collect::<Vec<_>>()
    }) {
        for (at, way) in found {
            n += 1;
            turned.see(way, at);
        }
    }
    out.push(
        most(
            "step_drive.backwards",
            "Encoder or winding with swapped wires: how far the motor turns before the drive refuses it",
            turned.value(),
            "turns",
            0.02,
        )
        .worst(turned.at.clone())
        .basis(format!("{SIM}. Limit: one period of the 50 of the motor"))
        .note(format!("{n} starts: every axis with a brake and the four fastest of the small motor, from 4 places")),
    );
    let (e, _, _) = wrong(|m| m.wired = false);
    out.push(
        most(
            "step_drive.no_motor",
            "Plug of the motor left out: 0 if the drive says so",
            (e != 0xFF01) as u8 as f64,
            "",
            0.0,
        )
        .worst(format!("fault {e:04X}h"))
        .basis(SIM),
    );
    // power goes while loads hang on the motors
    let hang = get(&|a| a.m.brake > 0.0 && a.m.weight > 0.0, &|a| a.m.mm(a.m.weight / a.m.j), 8);
    for (id, question, only) in [
        ("step_drive.stop_drop", "A stop cuts 48 V and the 24 V of the brakes: how far a hanging axis sinks", false),
        (
            "step_drive.bus_drop",
            "Only the 48 V fail: how far a hanging axis sinks until the drive has shut the brakes",
            true,
        ),
    ] {
        let mut drop = Worst::most();
        for part in side_by_side(fours(&hang), |four| {
            let (mut rig, _) = start(&four, |_| ());
            rig.wait(0.2);
            let from: Vec<f64> = rig.motors.iter().map(|m| m.q).collect();
            rig.feed.on = false;
            if !only {
                rig.aux = 0.0;
            }
            let mut far = [0.0f64; 4];
            for _ in 0..(1.0 / PERIOD) as usize {
                rig.period();
                for (k, a) in four.iter().enumerate() {
                    far[k] = far[k].max(a.m.mm((rig.motors[k].q - from[k]).abs()));
                }
            }
            four.iter().zip(far).map(|(a, f)| (a.m.axis.clone(), f)).collect::<Vec<_>>()
        }) {
            for (a, f) in part {
                drop.see(f, a);
            }
        }
        out.push(most(id, question, drop.value(), "mm", 0.1).worst(drop.at.clone()).basis(format!(
            "{SIM}. The brake shuts in 40 ms (physics/parameters.csv). Limit: SAG of Control/bench.py"
        )));
    }
    // the network goes
    let (mut rig, _) = start(&hang[..4], |_| ());
    let (zero, begin) = (rig.targets, rig.t);
    while rig.t < begin + 0.2 {
        for k in 0..4 {
            rig.targets[k] = zero[k] + 300.0 / 60.0 * 4000.0 * (rig.t - begin).min(0.2) * ((rig.t - begin) / 0.2);
        }
        rig.wait(CYCLE);
    }
    rig.line = false;
    let cut = rig.t;
    let mut shut = f64::NAN;
    while rig.t < cut + 1.0 {
        rig.period();
        if rig.motors[..4].iter().all(|m| m.grip > 0.95 && m.w.abs() < 0.05) {
            shut = rig.t - cut;
            break;
        }
    }
    out.push(
        most("step_drive.line_cut", "Network cable pulled at 300 rpm: time until all four axes stand on their brakes", shut, "s", 0.2)
            .basis(format!("{SIM}. The watchdog waits 0.1 s, the axis slows down, the brake shuts in 40 ms. Limit: Papers/step_drive_test.csv step 10")),
    );
    // all four lower their loads at full speed
    let down = get(&|a| a.m.weight > 0.0, &|a| a.m.weight * a.rpm, 4);
    let (mut rig, _) = start(&down, |_| ());
    let (zero, begin) = (rig.targets, rig.t);
    let sign: Vec<f64> = rig.motors.iter().map(|m| -m.weight.signum()).collect();
    while rig.t < begin + 1.0 {
        for (k, a) in down.iter().enumerate() {
            let t = rig.t - begin;
            let v = a.rpm / 60.0 * 4000.0;
            rig.targets[k] = zero[k] + sign[k] * v * if t < 0.3 { t * t / 0.6 } else { t - 0.15 };
        }
        rig.wait(CYCLE);
    }
    let still = (0..4).filter(|k| rig.status(*k).0 & 0x6F == 0x27).count();
    out.push(
        most(
            "step_drive.bus_lower",
            "Highest supply voltage while the four heaviest loads go down at full speed on one board",
            if still == 4 { rig.feed.most } else { 99.0 },
            "V",
            60.0,
        )
        .worst(down.iter().map(|a| a.m.axis.clone()).collect::<Vec<_>>().join(", "))
        .basis(SIM)
        .note(format!("the braking resistor took {:.2} J", rig.feed.joule)),
    );
    out
}

pub fn run(d: &Design) -> Vec<Finding> {
    let all = axes(d);
    // somebody who looks at one result, as each planted fault does, waits only for the part that gives it
    let look = |ids: &[&str]| ids.iter().any(|i| d.wants(&format!("step_drive.{i}")));
    let mut out = vec![];
    if look(&["lag", "rest", "ready", "amps", "open_loop", "faults", "belt_lag", "belt_faults", "belt_hum", "bus_stop"])
    {
        out.extend(moves(d, &all));
    }
    if look(&["any_start"]) {
        out.extend(spread(&all));
    }
    if look(&["any_place", "start_drop"]) {
        out.extend(places(&all));
    }
    if look(&["blocked", "encoder_out", "backwards", "no_motor", "stop_drop", "bus_drop", "line_cut", "bus_lower"]) {
        out.extend(trouble(&all));
    }
    if look(&["blind_drop", "blind_start"]) {
        out.extend(blind(&all));
    }
    if look(&["chance"]) {
        out.push(chance(d, 40_000));
    }
    if look(&["any_brake"]) {
        out.extend(brakes(&all));
    }
    if look(&["press"]) {
        out.extend(push(&all));
    }
    if look(&["bus_four"]) {
        // of the 720 groups in the long test: the first four go above 60 V without the limit, N01/X1 group 1 is the highest with it
        let groups = [
            ("N07/R11", 22),
            ("N07/R11", 11),
            ("N07/R11", 10),
            ("N07/R11", 2),
            ("N07/R11", 9),
            ("N07/R11", 18),
            ("N01/X1", 1),
            ("N01/X1", 13),
            ("N01/X1", 3),
            ("N01/X1", 22),
            ("N01/X1", 9),
            ("N01/X1", 24),
        ];
        let (high, bad) = supply(&all, &groups, None);
        out.push(
            most(
                "step_drive.bus_four",
                "Highest supply voltage when four equal heavy axes on one board brake at the same moment",
                if bad.is_empty() { high.first().map(|h| h.0) } else { Some(99.0) },
                "V",
                58.0,
            )
            .worst(if bad.is_empty() { high.first().map_or(String::new(), |h| h.1.clone()) } else { bad.join(", ") })
            .basis(format!(
                "{SIM}. A supply set to 50 V and a capacitor that has lost a fifth. Limit: 2 V below the 60 V at which the firmware switches off"
            ))
            .note("no board of the line carries four such axes"),
        );
    }
    let (table, firm) = (guards(d), GUARDS);
    let differ: Vec<String> = [
        ("proof", table.proof, firm.proof),
        ("astray", table.astray, firm.astray),
        ("calm", table.calm, firm.calm),
        ("hum", table.hum, firm.hum),
        ("soft", table.soft, firm.soft),
        ("most", table.most, firm.most),
        ("sure", table.sure, firm.sure),
    ]
    .iter()
    .filter(|(_, a, b)| a != b)
    .map(|(n, a, b)| format!("{n}: {a} in the table, {b} in the firmware"))
    .collect();
    out.push(
        none("step_drive.guards", "Protections of the drive that differ between table and firmware", "figures", &differ, 5)
            .basis("electronics/D4/guards.csv against GUARDS of electronics/D4/core/src/motor.rs. All simulations here run with the table"),
    );
    out.push(missing(
        "step_drive.processor",
        "Time that the processor needs for one period of 40 us",
        "measure it on the first board: electronics/D4/chip/src/bin/d4.rs keeps the longest period in its second word of memory",
        "6400 clock steps are there. The program for the chip has never run",
    ));
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::judge::Status;

    /// Slower still, so only on request: the axes that hang start with other loads, other friction and other brakes than the tables say.
    /// None may fail or move by more than 1.5 mm.
    #[test]
    #[ignore]
    fn hanging_axes_start_with_other_loads() {
        let all = axes(&Design::here());
        let heavy = hanging(&all);
        type Change = fn(&mut Stepper);
        let changes: [(&str, Change); 19] = [
            ("as it is", |_| ()),
            ("brake opens in 2 ms", |m| m.opens = 0.002),
            ("brake opens in 20 ms", |m| m.opens = 0.02),
            ("brake opens in 80 ms", |m| m.opens = 0.08),
            ("brake opens in 160 ms", |m| m.opens = 0.16),
            ("weight x 1.5", |m| m.weight *= 1.5),
            ("weight x 2", |m| m.weight *= 2.0),
            ("weight pulls the other way", |m| m.weight *= -1.0),
            ("friction x 0.3", |m| m.drag *= 0.3),
            ("friction x 2", |m| m.drag *= 2.0),
            ("inertia x 0.6", |m| m.j *= 0.6),
            ("inertia x 3", |m| m.j *= 3.0),
            ("inertia x 10", |m| m.j *= 10.0),
            ("no detent", |m| m.detent = 0.0),
            ("detent x 2.5", |m| m.detent *= 2.5),
            ("torque x 0.8", |m| m.k *= 0.8),
            ("inductance x 0.6", |m| m.henry *= 0.6),
            ("inductance x 1.5", |m| m.henry *= 1.5),
            ("weight x 1.5, friction x 0.3, brake in 2 ms", |m| {
                m.weight *= 1.5;
                m.drag *= 0.3;
                m.opens = 0.002;
            }),
        ];
        let jobs: Vec<(usize, usize, Vec<&Axis>)> = (0..changes.len())
            .flat_map(|c| (0..24).map(move |p| (c, p)))
            .flat_map(|(c, p)| fours(&heavy).into_iter().map(move |v| (c, p, v)))
            .collect();
        let bad: Vec<String> = side_by_side(jobs, |(c, p, four)| {
            let from = (p as f64 + 0.3) / 24.0 * TAU / 50.0;
            let (rig, begun) = start(&four, |r| {
                for m in &mut r.motors {
                    (m.q, m.load[0]) = (from, from);
                    changes[c].1(m);
                }
            });
            let each = four.iter().enumerate().filter_map(|(k, a)| {
                let way = a.m.mm(begun.moved[k]);
                let good = way <= 1.5 && !begun.ready[k].is_nan() && rig.status(k).2 == 0;
                (!good).then(|| format!("{} at {p}, {}: {way:.2} mm", a.m.axis, changes[c].0))
            });
            each.collect::<Vec<_>>()
        })
        .into_iter()
        .flatten()
        .collect();
        assert!(bad.is_empty(), "{bad:#?}");
    }

    /// Slower still: the softest belts from 100 places of a period, half as stiff and as stiff as assumed.
    #[test]
    #[ignore]
    fn soft_belts_follow_from_a_hundred_places() {
        let d = Design::here();
        let all = axes(&d);
        let soft = soft(&d, &all);
        let jobs: Vec<(f64, f64, Vec<&Axis>)> = [0.5, 1.0]
            .iter()
            .flat_map(|f| (0..100).map(move |p| (*f, p as f64 / 100.0)))
            .flat_map(|(f, p)| fours(&soft).into_iter().map(move |v| (f, p, v)))
            .collect();
        let (sway, shaken, hum, ready) = belts(&d, jobs);
        println!("furthest behind {:.3} at {}", sway.v, sway.at);
        println!("largest current at rest {:.3} at {}", hum.v, hum.at);
        println!("ready at the latest after {:.3} s at {}", ready.v, ready.at);
        // the same without the peace while it learns
        let mut rough = axes(&d);
        rough.iter_mut().for_each(|a| a.guards.calm = 0.0);
        let rough = super::soft(&d, &rough);
        let jobs = (0..100).flat_map(|p| fours(&rough).into_iter().map(move |v| (0.5, p as f64 / 100.0, v))).collect();
        let worse = belts(&d, jobs).0;
        println!("without peace furthest behind {:.3} at {}", worse.v, worse.at);
        assert!(worse.v > 1.5);
        assert!(shaken.is_empty(), "{shaken:#?}");
        assert!(sway.v <= 1.5 && hum.v <= 0.5 && ready.v <= 3.0);
    }

    /// Slower still: four equal axes on one board, 750 groups of motors that stand anywhere.
    #[test]
    #[ignore]
    fn four_equal_axes_never_switch_the_board_off() {
        let all = axes(&Design::here());
        let mut names: Vec<&str> = vec!["N01/X1", "N07/R11"];
        for a in hardest(&all).into_iter().filter(|a| setting(&a.m.kind).1) {
            if !names.contains(&a.m.axis.as_str()) {
                names.push(&a.m.axis);
            }
        }
        names.truncate(25);
        let groups: Vec<(&str, u64)> = names.iter().flat_map(|a| (0..30).map(move |g| (*a, g))).collect();
        let (high, bad) = supply(&all, &groups, None);
        let (free, _) = supply(&all, &groups, Some(999.0));
        println!("{} axes, highest {:.2} V at {}", names.len(), high[0].0, high[0].1);
        for (n, (v, at)) in free.iter().enumerate().take(20) {
            println!(
                "without the limit {v:.2} V at {at}, with it number {} is {:.2} V at {}",
                n + 1,
                high[n].0,
                high[n].1
            );
        }
        assert!(bad.is_empty(), "{bad:#?}");
        assert!(high[0].0 <= 58.0 && free[0].0 > 60.0);
    }

    /// Slower still: encoders of two motors in each other's plugs, both pushed at the same moment.
    #[test]
    #[ignore]
    fn by_chance_hardly_a_foreign_encoder_passes() {
        let found = chance(&Design::here(), 200_000);
        println!("200,000 proofs, {} passed", found.value.unwrap_or(f64::NAN));
        assert!(found.value.is_some_and(|v| v <= 4.0));
    }

    /// Slow: some hundred moves and starts with the firmware in the loop.
    #[test]
    fn firmware_holds_the_axes_of_the_factory() {
        let found = run(&Design::here());
        found.iter().for_each(|f| println!("{}  {} | {}", f.line(), f.worst, f.note));
        let not = |s: Status| found.iter().filter(|f| f.status == s).map(|f| f.id.as_str()).collect::<Vec<_>>();
        assert_eq!(not(Status::Fail), [""; 0]);
        assert_eq!(not(Status::NoData), ["step_drive.processor"]);
    }
}
