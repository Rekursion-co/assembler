//! Motors, screws, brakes and the supplies that feed them, in steps of two milliseconds.
//!
//! Every motor follows its target the way a real drive does: a position controller asks for a torque, the motor gives at
//! most what its curve allows at this speed and voltage, and mass, weight, friction and the force of the work decide what
//! moves. The power goes through the supply of its circuit. A supply that is asked for more than it can give loses voltage,
//! and then every motor on it gets weaker. A load that goes down feeds energy back and raises the voltage.

use std::f64::consts::PI;

use super::motors::Motors;
use super::values::Values;

pub const DT: f64 = 0.002; // s
const SETTLED: f64 = 2e-4; // rad. A motor that is nearer to its target than this and stands still is left alone
const STOP: f64 = 0.15; // s, the even braking of the control program, Control/ethercat.py

/// The supply behind one breaker: 48 V for step motors, or the rectified mains of the servos.
#[derive(Clone, Debug)]
pub struct Supply {
    pub name: String,
    pub servo: bool,
    set: f64,
    pub volts: f64,
    farad: f64,
    pub limit: f64, // A
    pub over: f64,  // s of overload
    pub over_most: f64,
    pub dead: bool,
    pub clamp: bool, // a brake chopper with its resistor
    clamp_at: f64,
    clamp_ohm: f64,
    low: f64,
    high: f64,
    amps: f64,
    pub burnt: f64, // J in the resistor
    pub least: f64,
    pub most: f64,
    pub amps_most: f64,
    pub watts: f64, // taken now, negative when a load gives energy back
    pub joule: f64,
}

impl Supply {
    fn step(&mut self, h: f64, live: bool, trip: f64) {
        let ask = self.watts / self.volts.max(5.0);
        // the supply brings its output back to the set value within some milliseconds
        let fill = (self.set - self.volts) * self.farad / 0.004;
        self.amps = if live && !self.dead { (ask + fill).max(0.0).min(self.limit) } else { 0.0 };
        let burn = if self.clamp && self.volts > self.clamp_at { self.volts / self.clamp_ohm } else { 0.0 };
        self.burnt += burn * self.volts * h;
        self.volts = (self.volts + h * (self.amps - ask - burn) / self.farad).max(0.0);
        self.over = if ask > self.limit && !self.servo { self.over + h } else { 0.0 };
        self.over_most = self.over_most.max(self.over);
        self.dead |= self.over > trip;
        self.least = self.least.min(self.volts);
        self.most = self.most.max(self.volts);
        self.amps_most = self.amps_most.max(self.amps);
        self.joule += self.watts * h;
    }
}

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Go {
    Stands,
    Moves,
    Brakes,
}

/// The state of one motor. Angles in radians of the motor from home.
#[derive(Clone, Debug)]
pub struct State {
    pub at: f64,
    pub speed: f64,
    memory: f64,
    pub target: f64, // where the program wants the motor now
    target_speed: f64,
    from: f64,
    to: f64,
    since: f64,
    takes: f64,
    pub go: Go,
    wanted: bool,
    ready: f64, // when the drive has its torque
    pub on: bool,
    pub brake_at: f64, // when the brake was told to shut, infinite while it is open
    pub fault: &'static str,
    pub jam: f64,     // Nm that hold a motor back: a crash, for planted faults
    pub slip: f64,    // share of the movement that a loose coupling loses, for planted faults
    pub load_at: f64, // where the load really is
    pub off: f64,     // largest difference to where the motor says it is
    torque: f64,
    pub acc: f64,
    awake: bool,
    pub heat: f64, // J lost since the last look
    pub lag: f64,  // largest, rad
    pub used: f64, // largest share of the torque
    kp: f64,
    kd: f64,
    ki: f64,
    give_up: f64, // largest lag that the drive allows
    rest_watts: f64,
}

impl State {
    pub fn awake(&mut self) {
        self.awake = true;
    }
}

pub struct Drives {
    pub m: Motors,
    pub s: Vec<State>,
    pub u: Vec<Supply>,
    pub now: f64,
    pub live: bool, // the mains is there
    trip_s: f64,
    drive_on_s: f64,
    brake_hold_s: f64,
    brake_close_s: f64,
    lock_share: f64,
    idle_w: f64,
    loss_share: f64,
}

impl Drives {
    /// clamped: circuits with a brake chopper and a resistor.
    pub fn new(m: Motors, p: &Values, clamped: &[String]) -> Drives {
        let supply = |(i, name): (usize, &String)| {
            let servo = name.contains("-S");
            let n = m.all.iter().filter(|x| x.circuit == i).count() as f64;
            let mf = p.get("supply.capacitor_mF") + p.get("drive.capacitor_mF") * n;
            let set = if servo { 325.0 } else { 48.0 };
            let of = |a: f64, b: f64| if servo { a } else { b };
            Supply {
                name: name.clone(),
                servo,
                set,
                volts: set,
                farad: of(0.6e-3 * n, mf * 1e-3), // servos: 330 and 880 uF, usual for 100 and 400 W
                limit: of(16.0, 10.0 * p.get("supply.limit_share")),
                over: 0.0,
                over_most: 0.0,
                dead: false,
                clamp: clamped.contains(name),
                clamp_at: of(385.0, p.get("clamp.on_V")),
                clamp_ohm: of(100.0, p.get("clamp.ohm")),
                low: of(200.0, p.get("drive.low_V")),
                high: of(410.0, p.get("drive.high_V")),
                amps: 0.0,
                burnt: 0.0,
                least: set,
                most: set,
                amps_most: 0.0,
                watts: 0.0,
                joule: 0.0,
            }
        };
        let u = m.circuits.iter().enumerate().map(supply).collect();
        let lock = p.get("drive.lock_share");
        let state = |x: &super::motors::Motor| {
            // the motor pulls like a spring between its shaft and its target, well damped, and a slow memory takes the rest away
            let kp = x.still / p.get("drive.stiff_deg").to_radians();
            let need = (x.weight / x.still.max(1e-9)).min(1.0);
            let share = if x.servo { need } else { need.max(lock) };
            let phases = if x.servo { 1.5 } else { 1.0 };
            State {
                at: 0.0,
                speed: 0.0,
                memory: 0.0,
                target: 0.0,
                target_speed: 0.0,
                from: 0.0,
                to: 0.0,
                since: 0.0,
                takes: 1.0,
                go: Go::Stands,
                wanted: false,
                ready: f64::INFINITY,
                on: false,
                brake_at: -1.0,
                fault: "",
                jam: 0.0,
                slip: 0.0,
                load_at: 0.0,
                off: 0.0,
                torque: 0.0,
                acc: 0.0,
                awake: true,
                heat: 0.0,
                lag: 0.0,
                used: 0.0,
                kp,
                kd: 1.4 * (kp * x.j).sqrt(),
                ki: kp / 0.05,
                give_up: if x.servo { 20000.0 / 131072.0 } else { p.get("drive.lag_turn") } * 2.0 * PI,
                rest_watts: (share * x.amps).powi(2) * x.ohm * phases,
            }
        };
        Drives {
            s: m.all.iter().map(state).collect(),
            u,
            now: 0.0,
            live: true,
            trip_s: p.get("supply.trip_s"),
            drive_on_s: p.get("drive.on_s"),
            brake_hold_s: p.get("drive.brake_hold_s"),
            brake_close_s: p.get("brake.close_ms") / 1000.0,
            lock_share: lock,
            idle_w: p.get("drive.idle_W"),
            loss_share: p.get("drive.loss_share"),
            m,
        }
    }

    // --- orders of the program ---

    /// A smooth move to an angle.
    pub fn go(&mut self, i: usize, to: f64, seconds: f64) {
        let s = &mut self.s[i];
        (s.from, s.to, s.since, s.takes) = (s.target, to, self.now, seconds.max(0.02));
        (s.go, s.awake) = (Go::Moves, true);
    }

    pub fn halt(&mut self, i: usize) {
        let s = &mut self.s[i];
        if s.go == Go::Moves {
            (s.from, s.to, s.since, s.takes, s.go) = (s.target, s.target_speed, self.now, STOP, Go::Brakes);
        }
    }

    /// Torque wanted or not. A drive works its brake by itself.
    pub fn power(&mut self, i: usize, on: bool) {
        let s = &mut self.s[i];
        if on && !s.wanted {
            (s.wanted, s.ready) = (true, self.now + self.drive_on_s);
        } else if !on && s.wanted {
            (s.wanted, s.awake) = (false, true);
            if s.brake_at == f64::INFINITY {
                s.brake_at = self.now;
            }
        }
    }

    /// The springs shut all brakes as soon as their coils have no current.
    pub fn brakes_lose_power(&mut self) {
        for s in self.s.iter_mut().filter(|s| s.brake_at == f64::INFINITY) {
            (s.brake_at, s.awake) = (self.now, true);
        }
    }

    pub fn trip(&mut self, i: usize, why: &'static str) {
        let s = &mut self.s[i];
        (s.fault, s.on, s.awake) = (why, false, true);
        if s.brake_at == f64::INFINITY {
            s.brake_at = self.now;
        }
    }

    /// Puts a motor somewhere, at rest.
    pub fn place(&mut self, i: usize, at: f64) {
        let s = &mut self.s[i];
        (s.at, s.target, s.load_at, s.memory, s.speed) = (at, at, at, 0.0, 0.0);
    }

    /// Gives every place another name, when a camera or a home switch has shown where an axis really is.
    pub fn shift(&mut self, i: usize, by: f64) {
        let s = &mut self.s[i];
        for v in [&mut s.at, &mut s.target, &mut s.from, &mut s.load_at] {
            *v -= by;
        }
        if s.go != Go::Brakes {
            s.to -= by;
        }
    }

    /// One round of the control program. Motors that rest are not calculated again.
    pub fn step(&mut self, dt: f64) {
        let now = self.now;
        let mut rest = vec![0.0; self.u.len()];
        let mut busy: Vec<usize> = vec![];
        for (i, (s, x)) in self.s.iter_mut().zip(&self.m.all).enumerate() {
            if s.wanted && !s.on && now >= s.ready && s.fault.is_empty() {
                (s.on, s.brake_at, s.awake) = (true, f64::INFINITY, true);
                (s.target, s.target_speed, s.memory, s.go) = (s.at, 0.0, 0.0, Go::Stands);
            }
            // it shuts the brake, holds on until it grips and lets go. Without a brake it lets go at once
            let hold = if x.brake > 0.0 { self.brake_hold_s } else { 0.0 };
            if s.on && !s.wanted && now >= s.brake_at + hold - 1e-9 {
                (s.on, s.awake) = (false, true);
            }
            s.acc = 0.0;
            if s.awake {
                busy.push(i);
            } else {
                rest[x.circuit] += if s.on { s.rest_watts } else { 0.0 } + if s.wanted { self.idle_w } else { 0.0 };
                s.heat += if s.on { s.rest_watts * dt } else { 0.0 };
            }
        }
        let n = (dt / DT).round().max(1.0) as usize;
        let h = dt / n as f64;
        let calm = |u: &Supply| (u.volts - u.set).abs() < 0.5 && !u.dead;
        if busy.is_empty() && self.live && self.u.iter().all(calm) {
            for (u, w) in self.u.iter_mut().zip(rest) {
                u.watts = w;
                u.amps = w / u.set;
                u.over = 0.0;
                u.joule += w * dt;
            }
        } else {
            let before: Vec<f64> = busy.iter().map(|&i| self.s[i].speed).collect();
            for k in 0..n {
                let t = now + (k + 1) as f64 * h;
                self.u.iter_mut().zip(&rest).for_each(|(u, w)| u.watts = *w);
                for &i in &busy {
                    let x = self.m.all[i].circuit;
                    self.u[x].watts += self.motor(i, t, h, self.u[x].volts);
                }
                let (live, trip) = (self.live, self.trip_s);
                self.u.iter_mut().for_each(|u| u.step(h, live, trip));
            }
            for (&i, w) in busy.iter().zip(before) {
                let (s, x) = (&mut self.s[i], &self.m.all[i]);
                s.acc = (s.speed - w) / dt;
                let still = s.go == Go::Stands && s.speed == 0.0;
                let quiet = if s.on {
                    (s.target - s.at).abs() < SETTLED
                } else {
                    let grip = if now + dt >= s.brake_at + self.brake_close_s { x.brake } else { 0.0 };
                    x.weight <= x.drag + x.loss * x.weight + grip + s.jam && !s.wanted
                };
                s.awake = !(still && quiet);
            }
        }
        self.now += dt;
        for c in 0..self.u.len() {
            let why = match &self.u[c] {
                u if u.volts < u.low => "voltage too low",
                u if u.volts > u.high => "voltage too high",
                _ => continue,
            };
            for i in 0..self.s.len() {
                if self.m.all[i].circuit == c && self.s[i].on {
                    self.trip(i, why);
                }
            }
        }
        for i in busy {
            let s = &self.s[i];
            if s.on && (s.target - s.at).abs() > s.give_up {
                self.trip(i, "lost its place");
            }
        }
    }

    /// One motor for h seconds. Returns the watts that its drive takes.
    fn motor(&mut self, i: usize, t: f64, h: f64, volts: f64) -> f64 {
        let (s, x) = (&mut self.s[i], &self.m.all[i]);
        let u = ((t - s.since) / s.takes).min(1.0);
        let old = s.target;
        s.target = match s.go {
            Go::Moves => s.from + (s.to - s.from) * u.powi(3) * (10.0 - 15.0 * u + 6.0 * u * u),
            Go::Brakes => s.from + s.to * s.takes * (u - u * u / 2.0),
            Go::Stands => s.target,
        };
        s.target_speed = (s.target - old) / h;
        let ends = if s.go == Go::Moves { s.to } else { s.target };
        let far = s.to.abs() >= s.from.abs();
        if u >= 1.0 {
            s.go = Go::Stands;
        }
        let rpm = s.speed.abs() * 30.0 / PI;
        let can = if s.on { x.can(rpm, volts) } else { 0.0 };
        let working = s.on && (x.zone > 1e8 || (ends - s.target).abs() < x.zone && far);
        let press = if working { x.press } else { 0.0 };
        let grip = if t - h >= s.brake_at + self.brake_close_s { x.brake } else { 0.0 };
        // friction is always against the movement, and enough to hold a motor that nobody pushes
        let rub = (x.drag + press + x.loss * (x.weight + s.torque.abs() * 0.5) + grip + s.jam) * h / x.j;
        let slowed = |v: f64, by: f64| v.signum() * (v.abs() - by).max(0.0);
        let mut torque = 0.0;
        if s.on {
            // the spring and its damping are taken at the end of the step, so that a light rotor stays calm
            let pull = s.kp * (s.target - s.at) + s.kd * s.target_speed + s.ki * s.memory;
            let soft = 1.0 + (h * s.kd + h * h * s.kp) / x.j;
            let new = slowed((s.speed + h * pull / x.j) / soft, rub / soft);
            let want = s.kp * (s.target - s.at - h * new) + s.kd * (s.target_speed - new) + s.ki * s.memory + x.weight;
            torque = want.clamp(-can, can);
            let full = want.abs() > can;
            s.speed = if full { slowed(s.speed + h * (torque - x.weight) / x.j, rub) } else { new };
            s.at += h * s.speed;
            if !full {
                s.memory += (s.target - s.at) * h;
            }
            s.lag = s.lag.max((s.target - s.at).abs());
        } else {
            s.speed = slowed(s.speed - h * x.weight / x.j, rub);
            s.at += h * s.speed;
            s.memory = 0.0;
            s.target = if s.wanted { s.target } else { s.at };
        }
        s.load_at += h * s.speed * (1.0 - s.slip);
        s.off = s.off.max((s.at - s.load_at).abs());
        s.torque = torque;
        s.used = s.used.max(torque.abs() / can.max(1e-9));
        let share = if !s.on {
            0.0
        } else if x.servo {
            torque.abs() / x.still
        } else {
            (torque.abs() / can.max(1e-9)).max(self.lock_share)
        };
        let copper = share.min(1.5).powi(2) * x.amps * x.amps * x.ohm * if x.servo { 1.5 } else { 1.0 };
        let lost = copper + if s.on { x.iron * s.speed.abs() } else { 0.0 };
        let gives = torque * s.speed;
        s.heat += h * lost;
        gives + lost + gives.abs() * self.loss_share + if s.wanted { self.idle_w } else { 0.0 }
    }
}
