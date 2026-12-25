//! The simulated factory behind the real control program.
//!
//! The control program orders moves and outputs and reads places, temperatures and levels. The world passes the orders on
//! to simulated motors, supplies, heaters, pumps and the steel frame, and answers with what they do. So the program meets
//! lag, a voltage that sags, an oven that heats slowly and a leaking cup, and has to cope.
//!
//! Left out: the bytes on the wires (checks drivers and realpath), cables that chafe, collisions (check sweep).

use std::collections::{BTreeMap, HashMap};

use serde_json::{Value, json};

use super::Case;
use super::drives::{Drives, Go};
use super::frame::Frame;
use super::heat::{Broken, Orders, Oven, Warmth};
use super::plan::as_text;
use super::recipe;
use super::vacuum::Vacuum;
use super::values::Values;
use crate::judge::round;
use crate::table::{Design, array};

const ETA_24: f64 = 0.94; // NDR-480-24, data sheet
const ETA_HEAT: f64 = 0.90; // RSP-1000-48, data sheet
const ALWAYS_24: f64 = 0.7; // share of the logic current of the lists that flows all the time, as design/Electrical/Cabinets/heat.csv
const ROOM_C: f64 = 25.0;
const COOLS: f64 = 600.0; // s. An L12 of 34 g stores 30 J/K and gives 0.04 W/K to still air: 750 s. Estimate, trial T7 measures it
const FAN: &str = "N09/F4 Heater fan";
const INLET: &str = "Filtered cooling inlet";

/// A small actuator that a module drives without feedback. It is not simulated: it goes where it is told to.
#[derive(Clone, Default)]
struct Small {
    at: f64, // counts
    from: f64,
    to: f64,
    since: f64,
    takes: f64,
    speed: f64, // counts/s at full power
    share: f64, // a slow move is made of short pushes: share of the time in which the motor runs
    goes: bool,
    wanted: bool,
    on: bool,
    on_since: Option<f64>,
    shut: bool, // the brake order
    shut_at: f64,
    driven: f64, // s
    warm: f64,   // 1: as warm as a share of 20 % makes it, which is what the maker allows
    top_warm: f64,
}

/// Another heated body: the chuck strips and the nozzle of H-Polymer. Estimates from size and material, as in Control/sim.py.
struct Body {
    j_k: f64,
    w_k: f64,
    at: f64,
    seen: f64,
}

struct Heater {
    machine: String,
    main: usize, // outputs
    power: usize,
    watts: f64,
    volts48: bool,
    slot: String,       // of the thermocouples
    body: Option<Body>, // none: the oven
}

/// A motor for the program: one with a simulated drive, or a small actuator.
#[derive(Clone, Copy)]
enum Kind {
    Drive(usize),
    Small(usize),
}

/// What the program may read at any time, in the order of `names`. Refreshed after each step and each order.
#[derive(Default)]
pub struct Seen {
    pub at: Vec<f64>,     // counts
    pub demand: Vec<f64>, // counts
    pub flags: Vec<u8>,   // 1 has torque, 2 stands, 4 brake is shut, 8 fault
}

pub struct World {
    p: Values,
    pub names: Vec<String>,
    kinds: Vec<Kind>,
    counts: Vec<f64>, // for one radian
    opened: Vec<bool>,
    shut: Vec<bool>,
    machine: Vec<usize>, // of each simulated drive
    pub machines: Vec<String>,
    pub drives: Drives,
    small: Vec<Small>,
    warm: Warmth,
    frame: Frame,
    pub outputs: Vec<(String, String, u32, String)>, // machine, slot, channel, use
    out: Vec<bool>,
    amps: Vec<f64>,        // of each output
    fed: Vec<usize>,       // supply behind it
    supplies: Vec<String>, // of 24 V
    base24: Vec<f64>,
    load24: Vec<f64>,
    top24: Vec<f64>,
    phase: HashMap<String, usize>,
    heaters: Vec<Heater>,
    pub oven: Option<Oven>,
    fan: Option<usize>,
    inlet: Option<usize>,
    vac: Vec<Vacuum>,
    pumps: Vec<Vec<usize>>,
    valve: Vec<Option<usize>>,
    pub levels: Vec<(String, String, u32, usize)>, // machine, slot, channel, vacuum
    pub seen: Seen,
    now: f64,
    pub mains: bool,
    stop_at: Option<f64>,
    lost_at: Option<f64>,
    dc: f64,
    slow: f64,
    joule: f64,
    top_w: f64,
    phase_a: [f64; 3],
    at_work: Vec<bool>,
    shaken: Vec<f64>,
    next: f64,
    curve: Vec<[f64; 4]>, // each second: time, W of the mains, lowest 48 V, sway of the frame in mm
    board: Vec<(f64, f64)>, // time and °C of the hottest place of the board when the oven moves something
    force: [Vec<f64>; 2],
}

fn find(list: &[(String, String, u32, String)], machine: &str, test: impl Fn(&str) -> bool) -> Vec<usize> {
    list.iter().enumerate().filter(|(_, o)| o.0 == machine && test(&o.3)).map(|x| x.0).collect()
}

impl World {
    pub fn new(c: &Case, joints: &str) -> World {
        let drives = c.drives();
        let machines: Vec<String> = c.plan.machines.keys().cloned().collect();
        let mut w = World {
            p: c.p.clone(),
            names: vec![],
            kinds: vec![],
            counts: vec![],
            opened: vec![],
            shut: vec![],
            machine: drives.m.all.iter().map(|x| machines.iter().position(|m| *m == x.machine).unwrap()).collect(),
            small: vec![],
            warm: Warmth::new(drives.s.len(), &c.p),
            frame: Frame::new(c.d, &machines, &c.p, joints),
            outputs: vec![],
            out: vec![],
            amps: vec![],
            fed: vec![],
            supplies: vec![],
            base24: vec![],
            load24: vec![],
            top24: vec![],
            phase: HashMap::new(),
            heaters: vec![],
            oven: None,
            fan: None,
            inlet: None,
            vac: vec![],
            pumps: vec![],
            valve: vec![],
            levels: vec![],
            seen: Seen::default(),
            now: 0.0,
            mains: true,
            stop_at: None,
            lost_at: None,
            dc: 1.0,
            slow: 0.0,
            joule: 0.0,
            top_w: 0.0,
            phase_a: [0.0; 3],
            at_work: vec![true; machines.len()],
            shaken: vec![0.0; machines.len()],
            next: 0.0,
            curve: vec![],
            board: vec![],
            force: [vec![0.0; machines.len()], vec![0.0; machines.len()]],
            machines,
            drives,
        };
        for (i, x) in w.drives.m.all.iter().enumerate() {
            w.names.push(x.name.clone());
            w.kinds.push(Kind::Drive(i));
            w.counts.push(x.counts);
        }
        for (m, q) in &c.plan.machines {
            let small = q.axes.values().filter(|x| !x.servo);
            for (x, d) in small.flat_map(|x| x.drives.iter().map(move |d| (x, d))) {
                w.names.push(d.clone());
                w.kinds.push(Kind::Small(w.small.len()));
                w.counts.push(1.0);
                w.small.push(Small { shut: true, speed: x.speed * x.per_mm.abs(), ..Default::default() });
            }
            w.outputs.extend(q.outputs.iter().map(|(s, ch, u)| (m.clone(), s.clone(), *ch, u.clone())));
        }
        let n = w.names.len();
        (w.opened, w.shut) = (vec![false; n], vec![false; n]);
        w.seen = Seen { at: vec![0.0; n], demand: vec![0.0; n], flags: vec![0; n] };
        w.out = vec![false; w.outputs.len()];
        w.hang_heaters(c);
        w.hang_pumps(c);
        w.hang_loads(c.d);
        w.look();
        w
    }

    // --- what hangs on the outputs ---

    fn output(&self, machine: &str, slot: &str, channel: u32) -> Option<usize> {
        self.outputs.iter().position(|o| o.0 == machine && o.1 == slot && o.2 == channel)
    }

    fn hang_heaters(&mut self, c: &Case) {
        for (m, q) in &c.plan.machines {
            for (name, h) in &q.heaters {
                let at = |k: &str| {
                    let a = array(&h[k]);
                    self.output(m, &as_text(&a[0]), a[1].as_u64().unwrap() as u32).expect("output of a heater")
                };
                let body = |j_k: f64, w_k: f64| Some(Body { j_k, w_k, at: ROOM_C, seen: ROOM_C });
                let heater = Heater {
                    machine: m.clone(),
                    main: at("main"),
                    power: at("power"),
                    watts: h["watts"].as_f64().unwrap(),
                    volts48: name != "heater", // the nozzle of H-Polymer runs on 24 V
                    slot: as_text(&h["sensors"][0][0]),
                    body: match (m.as_str(), name.as_str()) {
                        ("N09", _) => None,
                        (_, "Heated chuck strips") => body(730.0, 1.0),
                        (_, "heater") => body(20.0, 0.12),
                        _ => panic!("no estimate for the heated body {m} {name}"),
                    },
                };
                self.heaters.push(heater);
            }
        }
        if self.heaters.iter().any(|h| h.body.is_none()) {
            let h = recipe::Heater::read(c.d);
            self.oven = Some(Oven::new(&c.p, h.watts, h.limit));
            self.fan = find(&self.outputs, "N09", |u| u == FAN).first().copied();
            self.inlet = find(&self.outputs, "N09", |u| u == INLET).first().copied();
        }
    }

    fn hang_pumps(&mut self, c: &Case) {
        for (m, q) in &c.plan.machines {
            let pumps = find(&self.outputs, m, |u| u.starts_with("Vacuum pump"));
            if pumps.is_empty() {
                continue;
            }
            for (slot, channel) in &q.levels {
                self.levels.push((m.clone(), slot.clone(), *channel, self.vac.len()));
            }
            self.valve.push(find(&self.outputs, m, |u| u == "Vacuum valve").first().copied());
            self.pumps.push(pumps);
            self.vac.push(Vacuum::new(m, &c.p));
        }
    }

    /// Current of everything that is switched, from the wire lists, and the 24 V supply behind it.
    fn hang_loads(&mut self, d: &Design) {
        self.supplies = ["P-L1", "P-L2", "P-L3", "P-S1", "P-S2", "P-S3", "P-S4"].map(String::from).to_vec();
        self.base24 = vec![0.0; self.supplies.len()];
        let feeds = d.rows("Electrical/feeds.csv");
        let on = |feed: &str| feeds.iter().find(|r| &r["feed"] == feed).map(|r| r["starts_at"].to_string());
        let of = |list: &[String], s: &str| list.iter().position(|x| x == s);
        for r in feeds.iter() {
            let Some(k) = of(&self.supplies, &r["starts_at"]) else { continue };
            if !r["feed"].contains("switched") && !r["feed"].contains("brakes") {
                self.base24[k] += r.f("load_A") * if r["feed"].contains("Battery") { 1.0 } else { ALWAYS_24 };
            }
        }
        let heating: Vec<usize> = self.heaters.iter().flat_map(|h| [h.main, h.power]).collect();
        let mut wires: BTreeMap<&str, Vec<(String, f64)>> = BTreeMap::new();
        for m in self.machines.iter().filter(|m| *m != "N02") {
            let list = d.rows(&format!("Machines/{m}/wires.csv"));
            let small = list.iter().filter(|w| &w["cable"] != "motor cable");
            wires.insert(m, small.map(|w| (w["device"].to_string(), w.f("amps"))).collect());
        }
        for (i, (m, _, _, u)) in self.outputs.iter().enumerate() {
            let stays = u.starts_with("Vacuum"); // stays on in a stop, so that nothing falls
            let (mut amps, mut fed) = (0.0, of(&self.supplies, "P-S4").unwrap());
            if let Some(w) = wires.get(m.as_str()).filter(|_| !heating.contains(&i) && u != FAN) {
                let mine = w.iter().find(|(dev, _)| u.starts_with(dev.as_str()) || dev.starts_with(u.as_str()));
                amps = mine.map_or(0.1, |x| x.1);
                let feed = format!("{m} {}", if stays { "logic" } else { "switched" });
                fed = on(&feed).and_then(|s| of(&self.supplies, &s)).unwrap_or(fed);
                if stays {
                    self.base24[fed] -= amps * ALWAYS_24; // the list counts it as always on
                }
            }
            self.amps.push(amps);
            self.fed.push(fed);
        }
        let braked = self.drives.m.all.iter().filter(|x| x.brake > 0.0).count() as f64;
        for r in feeds.iter().filter(|r| r["feed"].contains("brakes") && braked > 0.0) {
            if let Some(k) = of(&self.supplies, &r["starts_at"]) {
                self.base24[k] += r.f("load_A") * (braked / 120.0).min(1.0); // coils of the motor brakes
            }
        }
        (self.load24, self.top24) = (self.base24.clone(), self.base24.clone());
        for r in d.rows("Electrical/circuits.csv").iter() {
            let k = ["L1", "L2", "L3"].iter().position(|p| *p == &r["phase"]).expect("phase of a circuit");
            self.phase.insert(r["circuit"].into(), k);
        }
    }

    // --- orders of the program ---

    pub fn set(&mut self, k: usize, on: bool) {
        self.out[k] = on;
        self.load24.copy_from_slice(&self.base24);
        for (i, _) in self.out.iter().enumerate().filter(|x| *x.1) {
            self.load24[self.fed[i]] += self.amps[i];
        }
        self.top24.iter_mut().zip(&self.load24).for_each(|(a, b)| *a = a.max(*b));
    }

    pub fn torque(&mut self, k: usize, on: bool) {
        match self.kinds[k] {
            Kind::Drive(i) => {
                (self.shut[k], self.opened[k]) = (self.shut[k] && on, self.opened[k] && on);
                self.drives.power(i, on && !self.shut[k]);
            }
            Kind::Small(i) => self.small[i].wanted = on,
        }
        self.look_at(k);
    }

    /// A drive works its brake by itself: an open brake that is told to shut takes the torque away.
    pub fn brake(&mut self, k: usize, open: bool) {
        match self.kinds[k] {
            Kind::Drive(_) if open => self.opened[k] = true,
            Kind::Drive(i) if self.opened[k] => {
                self.shut[k] = true;
                self.drives.power(i, false);
            }
            Kind::Drive(_) => {}
            Kind::Small(i) => {
                let s = &mut self.small[i];
                if open == s.shut {
                    (s.shut, s.shut_at) = (!open, self.now);
                }
            }
        }
        self.look_at(k);
    }

    pub fn go(&mut self, k: usize, to: f64, seconds: f64) {
        match self.kinds[k] {
            Kind::Drive(i) => {
                if self.board.last().is_none_or(|b| b.0 < self.now) && self.drives.m.all[i].machine == "N09" {
                    let hot = self.oven.as_ref().map_or(0.0, |o| o.board[0].max(o.board[1]));
                    self.board.push((self.now, hot));
                }
                self.drives.go(i, to / self.counts[k], seconds);
            }
            Kind::Small(i) => {
                let s = &mut self.small[i];
                (s.from, s.to, s.since, s.takes, s.goes) = (s.at, to, self.now, seconds.max(0.02), true);
                s.share = if s.speed > 0.0 { ((to - s.at).abs() / (s.speed * s.takes)).min(1.0) } else { 0.0 };
            }
        }
        self.look_at(k);
    }

    pub fn halt(&mut self, k: usize) {
        match self.kinds[k] {
            Kind::Drive(i) => self.drives.halt(i),
            Kind::Small(i) => self.small[i].goes = false,
        }
        self.look_at(k);
    }

    /// Clears the fault of a drive if its supply is alive.
    pub fn clear(&mut self, k: usize) {
        if let Kind::Drive(i) = self.kinds[k] {
            let u = &self.drives.u[self.drives.m.all[i].circuit];
            if self.drives.live && !u.dead {
                self.drives.s[i].fault = "";
            }
        }
        self.look_at(k);
    }

    pub fn correct(&mut self, k: usize, by: f64) {
        match self.kinds[k] {
            Kind::Drive(i) => self.drives.shift(i, by / self.counts[k]),
            Kind::Small(i) => {
                let s = &mut self.small[i];
                (s.at, s.from, s.to) = (s.at - by, s.from - by, s.to - by);
            }
        }
        self.look_at(k);
    }

    pub fn fault(&self, k: usize) -> &str {
        match self.kinds[k] {
            Kind::Drive(i) => self.drives.s[i].fault,
            Kind::Small(_) => "",
        }
    }

    pub fn work(&mut self, machine: usize, on: bool) {
        self.at_work[machine] = on;
    }

    // --- answers ---

    /// Millivolts of a vacuum sensor.
    pub fn level(&self, k: usize) -> f64 {
        self.vac[self.levels[k].3].shows()
    }

    /// °C of a thermocouple. Not a number if nothing is there.
    pub fn temp(&self, machine: &str, slot: &str, channel: u32) -> f64 {
        let Some(h) = self.heaters.iter().find(|h| h.machine == machine && h.slot == slot) else { return f64::NAN };
        match &h.body {
            None => self.oven.as_ref().unwrap().shows(channel),
            Some(b) => b.seen + (if channel == 1 { 1.5 } else { -1.5 }) * (b.at - ROOM_C) / 200.0,
        }
    }

    fn look_at(&mut self, k: usize) {
        let (at, demand, flags) = match self.kinds[k] {
            Kind::Drive(i) => {
                let s = &self.drives.s[i];
                let brake = !s.on && self.now - s.brake_at > 0.1;
                let flags = [s.on, s.go == Go::Stands, brake, !s.fault.is_empty()];
                (s.at * self.counts[k], s.target * self.counts[k], flags)
            }
            Kind::Small(i) => {
                let s = &self.small[i];
                (s.at, s.at, [s.on, !s.goes, s.shut && self.now - s.shut_at > 0.04, false])
            }
        };
        (self.seen.at[k], self.seen.demand[k]) = (at, demand);
        self.seen.flags[k] = flags.iter().enumerate().map(|(b, on)| (*on as u8) << b).sum();
    }

    fn look(&mut self) {
        (0..self.names.len()).for_each(|k| self.look_at(k));
    }

    // --- time ---

    pub fn set_mains(&mut self, on: bool) {
        self.mains = on;
    }

    /// One round of the control program. safe: the safety controller lets the main contactors stay closed.
    pub fn step(&mut self, dt: f64, safe: bool) {
        // the safety controller by itself: after a stop the contactors open, whatever the program does
        self.stop_at = if safe { None } else { self.stop_at.or(Some(self.now)) };
        let closed = self.stop_at.is_none_or(|t| self.now - t < self.p.get("stop.contactor_s"));
        let fed = self.mains && closed;
        self.lost_at = if fed { None } else { self.lost_at.or(Some(self.now)) };
        let full = (480.0 * self.drives.u.len() as f64 * 0.3).max(1.0);
        let hold = self.p.get("supply.holdup_ms") / 1000.0 * (full / self.dc.max(1.0)).min(10.0);
        let still = self.lost_at.is_none_or(|t| self.now - t < hold);
        self.drives.live = still;
        if !still {
            self.drives.brakes_lose_power();
        }
        self.now += dt;
        self.warm_up(dt, fed);
        let mut goes = vec![false; self.machines.len()];
        (self.drives.s.iter().zip(&self.machine))
            .filter(|(s, _)| s.go != Go::Stands)
            .for_each(|(_, m)| goes[*m] = true);
        for (v, (pumps, valve)) in self.vac.iter_mut().zip(self.pumps.iter().zip(&self.valve)) {
            // pumps, valves and sensors hang on the supplies that stay on in a stop
            if self.mains || still {
                let moves = goes[self.machines.iter().position(|m| *m == v.machine).unwrap()];
                v.step(dt, pumps.iter().filter(|p| self.out[**p]).count(), valve.is_some_and(|v| self.out[v]), moves);
            } else {
                v.fall();
            }
        }
        self.small_ones(dt, safe);
        self.drives.step(dt);
        self.force.iter_mut().for_each(|f| f.fill(0.0));
        for (i, (s, x)) in self.drives.s.iter().zip(&self.drives.m.all).enumerate() {
            if s.acc != 0.0 && (x.dir == 'x' || x.dir == 'y') {
                self.force[(x.dir == 'y') as usize][self.machine[i]] -= x.kg * x.per_rad * s.acc;
            }
        }
        self.frame.step(&self.force, dt);
        self.watts(dt, fed);
        self.slow += dt;
        if self.slow >= 1.0 - 1e-9 {
            for (i, (s, x)) in self.drives.s.iter_mut().zip(&self.drives.m.all).enumerate() {
                self.warm.step(i, x, std::mem::take(&mut s.heat), self.slow);
            }
            self.slow = 0.0;
        }
        self.look();
    }

    fn lit(&self, k: Option<usize>) -> bool {
        k.is_some_and(|k| self.out[k])
    }

    fn warm_up(&mut self, dt: f64, fed: bool) {
        let orders: Vec<bool> = self.heaters.iter().map(|h| self.out[h.main] && self.out[h.power]).collect();
        let (fan, cooling) = (self.lit(self.fan), self.lit(self.inlet));
        for (h, heater) in self.heaters.iter_mut().zip(orders) {
            match (&mut h.body, &mut self.oven) {
                (Some(b), _) => {
                    let q = if heater && fed { h.watts } else { 0.0 };
                    b.at += dt * (q - b.w_k * (b.at - ROOM_C)) / b.j_k;
                    b.seen += (b.at - b.seen) * (dt / 3.0).min(1.0);
                }
                (None, Some(o)) => o.step(dt, Orders { heater, fan, cooling, power: fed }),
                _ => {}
            }
        }
    }

    /// The small actuators move as in the tests of the program. Their warmth counts the share of time they are driven: the maker allows 20 %.
    fn small_ones(&mut self, dt: f64, safe: bool) {
        for s in &mut self.small {
            if s.wanted && safe {
                let since = *s.on_since.get_or_insert(self.now);
                s.on |= self.now - since > 0.15;
            } else {
                (s.on, s.on_since, s.goes) = (false, None, false);
            }
            if s.goes {
                let u = ((self.now - s.since) / s.takes).min(1.0);
                if s.on {
                    s.at = s.from + (s.to - s.from) * u.powi(3) * (10.0 - 15.0 * u + 6.0 * u * u);
                }
                s.driven += dt * s.share;
                s.goes = u < 1.0;
            }
            s.warm += dt / COOLS * (if s.goes { 5.0 * s.share } else { 0.0 } - s.warm);
            s.top_warm = s.top_warm.max(s.warm);
        }
    }

    /// Everything that comes from the mains at this moment.
    fn watts(&mut self, dt: f64, fed: bool) {
        let mut phase = [0.0; 3];
        self.dc = 0.0;
        for u in &self.drives.u {
            let w = u.watts.max(0.0) / self.p.get("supply.efficiency");
            self.dc += w;
            phase[self.phase[&u.name]] += w;
        }
        for (s, a) in self.supplies.iter().zip(&self.load24) {
            if fed || !s.contains('S') {
                phase[self.phase[s]] += a * 24.0 / ETA_24;
            }
        }
        let hot = self.heaters.iter().filter(|h| h.volts48 && self.out[h.main] && self.out[h.power]);
        phase[self.phase["P-H1"]] += if fed { hot.map(|h| h.watts).sum::<f64>() / ETA_HEAT } else { 0.0 };
        let w = if self.mains { phase.iter().sum() } else { 0.0 };
        self.joule += w * dt;
        self.top_w = self.top_w.max(w);
        for (a, w) in self.phase_a.iter_mut().zip(phase) {
            *a = a.max(w / self.p.get("mains.V") / 0.94);
        }
        for m in 0..self.machines.len() {
            if self.at_work[m] {
                self.shaken[m] = self.shaken[m].max(self.frame.shakes(m));
            }
        }
        if self.now >= self.next {
            self.next = self.now.floor() + 1.0;
            let volts = self.drives.u.iter().filter(|u| !u.servo).map(|u| u.volts).fold(48.0, f64::min);
            self.curve.push([self.now, w, volts, self.frame.q[0].hypot(self.frame.q[1])]);
        }
    }

    // --- planted faults ---

    /// Breaks something, to see whether the control program and the judges notice. Returns false for a word it does not know.
    pub fn spoil(&mut self, what: &str) -> bool {
        let (kind, name) = what.split_once(' ').unwrap_or((what, ""));
        let mine: Vec<usize> = (0..self.drives.s.len()).filter(|i| self.drives.m.all[*i].axis == name).collect();
        let circuit = self.drives.u.iter().position(|u| u.name == name);
        match kind {
            "jam" => mine.iter().for_each(|i| {
                self.drives.s[*i].jam = 3.0 * self.drives.m.all[*i].still;
                self.drives.s[*i].awake();
            }),
            "slip" => mine.iter().for_each(|i| self.drives.s[*i].slip = 0.02),
            "brake" => mine.iter().for_each(|i| self.drives.m.all[*i].brake = 0.0),
            "gearing" => {
                // the motor was set to other counts for a turn than the program reckons with
                for k in 0..self.names.len() {
                    if matches!(self.kinds[k], Kind::Drive(i) if mine.contains(&i)) {
                        self.counts[k] *= 2.0;
                    }
                }
                mine.iter().for_each(|i| self.drives.m.all[*i].counts *= 2.0);
            }
            "supply" => circuit.iter().for_each(|c| self.drives.u[*c].limit = 0.2),
            "resistor" => circuit.iter().for_each(|c| self.drives.u[*c].clamp = false),
            "cup" => self.vac.iter_mut().filter(|v| v.machine == name).for_each(|v| v.torn = 25.0),
            "relay" | "fan" | "dead" | "sensor" => {
                let broken = match kind {
                    "relay" => Broken::Relay,
                    "fan" => Broken::Fan,
                    "dead" => Broken::Dead,
                    _ => Broken::Sensor,
                };
                self.oven.iter_mut().for_each(|o| o.broken = broken);
            }
            _ => return false,
        }
        let (named, there) = (!name.is_empty(), !mine.is_empty() || circuit.is_some());
        !named || there || self.vac.iter().any(|v| v.machine == name)
    }

    // --- the end ---

    /// Everything that a judge needs, as one object.
    pub fn report(&self) -> Value {
        let r = |v: f64| round(v, 3);
        let motor = |(i, (s, x)): (usize, (&super::drives::State, &super::motors::Motor))| {
            json!({
                "axis": x.axis, "drive": x.name, "machine": x.machine, "turns": x.turns,
                "lag": r(x.mm(s.lag).abs()), "used": r(s.used), "fault": s.fault,
                "off": r(x.mm(s.off).abs()),
                "body": r(self.warm.top_body[i]), "wind": r(self.warm.top_wind[i]), "limit": x.limit_c,
            })
        };
        let supply = |u: &super::drives::Supply| {
            json!({
                "name": u.name, "servo": u.servo, "least": r(u.least), "most": r(u.most), "amps": r(u.amps_most),
                "limit": r(u.limit), "over_s": r(u.over_most), "dead": u.dead, "burnt": r(u.burnt), "joule": r(u.joule),
            })
        };
        let small = |(k, kind): (usize, &Kind)| match kind {
            Kind::Small(i) => Some(json!({
                "drive": self.names[k], "driven": r(self.small[*i].driven), "warm": r(self.small[*i].top_warm),
            })),
            _ => None,
        };
        let vac = |v: &Vacuum| json!({"machine": v.machine, "held": r(v.held), "least": r(v.least), "cup": r(v.cup), "dropped": v.dropped});
        let solder = |s: &super::heat::Solder| {
            json!({
                "peak": r(s.peak), "liquid": r(s.liquid), "soak": r(s.soak), "ramp": r(s.ramp), "rise": r(s.rise),
                "fall": r(s.fall), "off": recipe::off(s),
            })
        };
        let oven = self.oven.as_ref().map(|o| {
            json!({
                "solder": o.solder.iter().map(solder).collect::<Vec<_>>(), "joule": r(o.joule), "cut_out": o.open,
                "trace": o.trace.iter().map(|t| t.map(|v| round(v, 1)).to_vec()).collect::<Vec<_>>(),
                "moves": self.board.iter().map(|b| vec![r(b.0), r(b.1)]).collect::<Vec<_>>(),
            })
        });
        let by = |names: &[String], v: &[f64]| -> Value {
            names.iter().zip(v).map(|(n, v)| (n.clone(), json!(r(*v)))).collect::<serde_json::Map<_, _>>().into()
        };
        let moved: Vec<f64> = (0..self.machines.len()).map(|m| self.frame.moved(m) * 1000.0).collect();
        json!({
            "seconds": r(self.now),
            "motors": self.drives.s.iter().zip(&self.drives.m.all).enumerate().map(motor).collect::<Vec<_>>(),
            "supplies": self.drives.u.iter().map(supply).collect::<Vec<_>>(),
            "small": self.kinds.iter().enumerate().filter_map(small).collect::<Vec<_>>(),
            "vacuum": self.vac.iter().map(vac).collect::<Vec<_>>(),
            "oven": oven,
            "amps24": by(&self.supplies, &self.top24),
            "phase_A": self.phase_a.map(r).to_vec(),
            "top_W": r(self.top_w),
            "kWh": round(self.joule / 3.6e6, 4),
            "shaken_mm_s2": by(&self.machines, &self.shaken),
            "moved_um": by(&self.machines, &moved),
            "curve": self.curve.iter().map(|c| c.map(r).to_vec()).collect::<Vec<_>>(),
        })
    }
}
