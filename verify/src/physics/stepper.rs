//! Step motors on the board D4 in steps of 5 microseconds: windings, rotor, load, brake, encoder, bridges and supply.
//!
//! The firmware of the board runs in it exactly as it will run on the chip. Everything around it is written here from the
//! equations of the machine, and shares nothing with the firmware but the values that go through its pins:
//!
//! winding      L di/dt = u - R i - e,   e_a = -K w sin(50 q),   e_b = K w cos(50 q)
//! torque       M = K (i_b cos(50 q) - i_a sin(50 q)) - M_detent sin(200 q)
//! mechanics    J dw/dt = M - weight - friction - brake
//! bridge       u = d U - 2 t_dead f U sign(i) - 2 R_on i
//!
//! The load is rigid, or it hangs on a spring with a little damping. The shut brake leaves the rotor some play: inside of it the rotor is free,
//! at each end it takes the disc of the brake along if it pushes harder than the brake holds.

use std::f64::consts::TAU;

use step_drive::board::{AXES, Board, Inputs, Outputs};

pub const PERIOD: f64 = 1.0 / step_drive::RATE as f64;
const PARTS: usize = 8;
const H: f64 = PERIOD / PARTS as f64;

/// Sine and cosine from plain arithmetic. Those of the computer differ in the last digit between Windows and Linux, and the steps of
/// encoder and converter make a visible difference of it after a second.
pub fn sin_cos(x: f64) -> (f64, f64) {
    use std::f64::consts::FRAC_PI_2;
    let n = (x / FRAC_PI_2).round();
    let r = x - n * FRAC_PI_2 - n * 6.123233995736766e-17; // what a f64 leaves of half of pi
    let z = r * r;
    let row = |first: f64, k: f64| {
        let (mut sum, mut part, mut k) = (first, first, k);
        for _ in 0..9 {
            part *= -z / (k * (k + 1.0));
            sum += part;
            k += 2.0;
        }
        sum
    };
    let (s, c) = (row(r, 2.0), row(1.0, 1.0));
    match n.rem_euclid(4.0) as u8 {
        0 => (s, c),
        1 => (c, -s),
        2 => (-s, -c),
        _ => (-c, s),
    }
}

/// One motor with its load. Torques in Nm at the motor.
#[derive(Clone, Debug)]
pub struct Stepper {
    pub k: f64, // Nm/A
    pub ohm: f64,
    pub henry: f64,
    pub j: f64, // kg m2 with the load
    /// Inertia behind a spring, its stiffness in Nm/rad and its damping in Nms/rad. It is not part of j.
    pub spring: Option<[f64; 3]>,
    pub weight: f64,
    pub drag: f64,
    /// Torque against the movement beyond an angle: the work of a press.
    pub press: f64,
    pub from: f64,
    pub detent: f64,
    pub brake: f64, // holding torque of the brake, 0: none
    /// Angle by which the rotor can turn while the brake is shut, and where its disc stands: the middle of this angle.
    pub play: f64,
    pub disc: Option<f64>,
    /// Counts for one turn. Below 0 the encoder counts backwards.
    pub counts: f64,
    /// The cable of the encoder is out since this count.
    pub pulled: Option<i32>,
    /// One of the two signals of the encoder never changes: a broken wire, or two that touch.
    pub half: bool,
    pub wired: bool,
    /// Something blocks the shaft.
    pub blocked: bool,
    /// Angle between a period of the rotor and count 0.
    pub skew: f64,
    /// Dead time of the drivers.
    pub dead: f64,
    /// The brake takes this long to shut and to open.
    pub shuts: f64,
    pub opens: f64,
    pub q: f64,
    pub w: f64,
    /// Angle and speed of the load behind the spring.
    pub load: [f64; 2],
    pub i: [f64; 2],
    pub grip: f64, // share of the brake torque, moves between 0 and 1
    pub start: i64,
    /// Copper loss since the start, J, and the largest current.
    pub joule: f64,
    pub most: f64,
    /// Part of the supply that the bridges want to give, largest value.
    pub duty: f64,
    /// What the supply has given to the motor, J.
    pub taken: f64,
}

impl Default for Stepper {
    fn default() -> Self {
        Stepper {
            k: 0.17,
            ohm: 0.9,
            henry: 2.5e-3,
            j: 1.0e-5,
            spring: None,
            weight: 0.0,
            drag: 0.01,
            press: 0.0,
            from: 0.0,
            detent: 0.01,
            brake: 0.0,
            play: 0.0,
            disc: None,
            counts: 4000.0,
            pulled: None,
            half: false,
            wired: true,
            blocked: false,
            skew: 0.3,
            dead: 0.58e-6,
            shuts: 0.04,
            opens: 0.04,
            q: 0.013,
            w: 0.0,
            load: [0.013, 0.0],
            i: [0.0; 2],
            grip: 1.0,
            start: 1000,
            joule: 0.0,
            most: 0.0,
            duty: 0.0,
            taken: 0.0,
        }
    }
}

impl Stepper {
    pub fn count(&self) -> i32 {
        let count = (self.start + (self.q / TAU * self.counts).floor() as i64) as i32;
        // with one signal alone the counter goes up at one edge and down at the next
        let seen = if self.half { self.start as i32 + matches!(count.rem_euclid(4), 1 | 2) as i32 } else { count };
        self.pulled.unwrap_or(seen)
    }

    /// Current taken from the supply. u: the wanted parts of the supply, None: all transistors are off.
    fn step(&mut self, h: f64, volts: f64, u: Option<[f64; 2]>, free: bool) -> f64 {
        let (s, c) = sin_cos(50.0 * self.q + self.skew);
        let mut taken = 0.0;
        for n in 0..2 {
            let e = self.k * self.w * [-s, c][n];
            let i = self.i[n];
            // while the current is near zero it changes its direction inside of a period, and the dead time has less effect
            let sign = (i / 0.15).clamp(-1.0, 1.0);
            let v = match u {
                Some(u) => {
                    self.duty = self.duty.max(u[n].abs());
                    let real = u[n] - 2.0 * self.dead / PERIOD * sign;
                    taken += real * i;
                    real * volts - 2.0 * 0.022 * i
                }
                // the diodes: the current runs into the supply until it is zero, and flows again only if the motor gives more than the supply has
                None if i != 0.0 => {
                    taken -= i.abs();
                    -(volts + 1.6) * i.signum()
                }
                None if e.abs() > volts + 1.6 => (volts + 1.6) * e.signum(),
                None => e,
            };
            let next = i + h / self.henry * (v - self.ohm * i - e);
            self.i[n] = if !self.wired || u.is_none() && i != 0.0 && next * i <= 0.0 { 0.0 } else { next };
            self.joule += self.ohm * i * i * h;
        }
        self.most = self.most.max(self.i[0].hypot(self.i[1]));
        let way = h / if free { self.opens } else { -self.shuts };
        self.grip = if self.brake > 0.0 { (self.grip - way).clamp(0.0, 1.0) } else { 0.0 };
        // the brake pulls only at the end of its time
        let brake = if self.grip > 0.5 { self.brake * (2.0 * self.grip - 1.0) } else { 0.0 };
        let push = self.k * (self.i[1] * c - self.i[0] * s) - self.detent * sin_cos(200.0 * self.q).0;
        let work = if self.press > 0.0 && self.q > self.from { self.press } else { 0.0 };
        // rubbing: slows down, and holds what is slower than it can stop in this step
        let rub = |w: f64, m: f64, j: f64, r: f64| {
            let after = w + h / j * m;
            let slow = h / j * r;
            if after.abs() <= slow { 0.0 } else { after - slow * after.signum() }
        };
        // the load rests at one end of the play. Where the rotor does not push against an end, the brake does nothing
        let half = 0.5 * self.play;
        let disc =
            *self.disc.get_or_insert(self.q + half * if self.weight == 0.0 { 0.0 } else { self.weight.signum() });
        let held = |w: f64, m: f64, j: f64, r: f64| {
            let free = rub(w, m, j, r);
            let ends = self.q - disc >= half - 1e-9 && free > 0.0 || self.q - disc <= 1e-9 - half && free < 0.0;
            if brake == 0.0 || self.play > 0.0 && !ends { free } else { rub(w, m, j, r + brake) }
        };
        match self.spring {
            None => {
                self.w = held(self.w, push - self.weight, self.j, self.drag + work);
                self.load = [self.q, self.w];
            }
            Some([j, stiff, damp]) => {
                let pull = stiff * (self.q - self.load[0]) + damp * (self.w - self.load[1]);
                self.load[1] = rub(self.load[1], pull - self.weight, j, self.drag + work);
                self.load[0] += self.load[1] * h;
                self.w = held(self.w, push - pull, self.j, 0.0);
            }
        }
        if self.blocked {
            self.w = 0.0;
        }
        self.q += self.w * h;
        self.disc = Some(disc.clamp(self.q - half, self.q + half));
        self.taken += taken * volts * h;
        taken
    }
}

/// The supply of the bridges: gives current up to a limit and takes none back.
#[derive(Clone, Debug)]
pub struct Feed {
    pub set: f64,
    pub on: bool,
    pub farad: f64,
    pub limit: f64,
    /// Braking resistor, 0: none is connected.
    pub ohm: f64,
    pub volts: f64,
    pub most: f64,
    pub least: f64,
    /// Heat in the braking resistor.
    pub joule: f64,
}

/// The board with its four motors.
pub struct Rig {
    pub board: Board,
    pub motors: [Stepper; AXES],
    pub feed: Feed,
    pub t: f64,
    pub out: Outputs,
    pub aux: f64,
    /// Error of the current measurement: share of the value, and A at zero.
    pub wrong: [[(f64, f64); 2]; AXES],
    /// The motor whose encoder each channel counts.
    pub encoder: [usize; AXES],
    pub targets: [f64; AXES],
    pub words: [u16; AXES],
    /// The control program sends process data.
    pub line: bool,
    n: u64,
}

pub fn feed() -> Feed {
    // 204 uF and 16 uF on the board. What the supply has at its output (parameters.csv: supply.capacitor_mF) is not counted
    Feed {
        set: 48.0,
        on: true,
        farad: 220e-6,
        limit: 10.0,
        ohm: 22.0,
        volts: 48.0,
        most: 48.0,
        least: 48.0,
        joule: 0.0,
    }
}

impl Rig {
    pub fn new(motors: [Stepper; AXES]) -> Rig {
        Rig {
            board: Board::default(),
            motors,
            feed: feed(),
            t: 0.0,
            out: Outputs::default(),
            aux: 24.0,
            wrong: [[(0.015, 0.02), (-0.015, -0.02)]; AXES],
            encoder: std::array::from_fn(|k| k),
            targets: [0.0; AXES],
            words: [0; AXES],
            line: true,
            n: 0,
        }
    }

    pub fn order(&mut self, axis: usize, index: u16, value: u32, bytes: usize) {
        let b = value.to_le_bytes();
        self.board.write(index + 0x800 * axis as u16, 0, &b[..bytes], true).expect("the board takes the order");
    }

    pub fn status(&self, axis: usize) -> (u16, i32, u16) {
        let mut b = [0; 64];
        self.board.give(&mut b);
        let b = &b[12 * axis..];
        (
            u16::from_le_bytes([b[0], b[1]]),
            i32::from_le_bytes([b[2], b[3], b[4], b[5]]),
            u16::from_le_bytes([b[6], b[7]]),
        )
    }

    /// One period of the bridges. What the firmware decides acts in the next period.
    pub fn period(&mut self) {
        if self.n % 100 == 0 {
            if self.line {
                let mut b = [0; 24];
                for k in 0..AXES {
                    b[6 * k..6 * k + 2].copy_from_slice(&self.words[k].to_le_bytes());
                    b[6 * k + 2..6 * k + 6].copy_from_slice(&(self.targets[k].round() as i32).to_le_bytes());
                }
                self.board.take(&b);
            }
            self.board.sync();
        }
        self.n += 1;
        const STEP: f64 = 3.3 / 4096.0 / 5.1 / 0.05; // A for one step of the converter
        let seen = |v: f64, (share, zero): (f64, f64)| ((v * (1.0 + share) + zero) / STEP).round() * STEP;
        let i = Inputs {
            amp: std::array::from_fn(|k| std::array::from_fn(|n| seen(self.motors[k].i[n], self.wrong[k][n]) as f32)),
            count: std::array::from_fn(|k| self.motors[self.encoder[k]].count()),
            trip: [false; AXES],
            bus: self.feed.volts as f32,
            aux: self.aux as f32,
            home: [0.0; AXES],
            hot: [40.0; 2],
            brakes: 0.0,
        };
        let now = std::mem::replace(&mut self.out, self.board.fast(i));
        for _ in 0..PARTS {
            let mut amps = 0.0;
            for (m, o) in self.motors.iter_mut().zip(now.axis) {
                let u = o.power.on.then_some([o.power.a as f64, o.power.b as f64]);
                amps += m.step(H, self.feed.volts, u, o.brake && self.aux > 12.0);
            }
            let f = &mut self.feed;
            if now.clamp && f.ohm > 0.0 {
                amps += f.volts / f.ohm;
                f.joule += f.volts * f.volts / f.ohm * H;
            }
            let give = if f.on { ((f.set - f.volts) * f.farad / 2e-4 + amps).clamp(0.0, f.limit) } else { 0.0 };
            f.volts = (f.volts + (give - amps) * H / f.farad).max(0.0);
            f.most = f.most.max(f.volts);
            f.least = f.least.min(f.volts);
        }
        self.t += PERIOD;
    }

    pub fn wait(&mut self, seconds: f64) {
        for _ in 0..(seconds / PERIOD).round() as usize {
            self.period();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn quiet() -> Stepper {
        Stepper { drag: 0.0, detent: 0.0, dead: 0.0, skew: 0.0, q: 0.0, load: [0.0; 2], ..Stepper::default() }
    }

    /// 4.8 V on 0.9 ohm, two transistors of 22 mohm and 2.5 mH. By hand: 5.0847 A at the end, 63.2 % of it after 2.648 ms.
    #[test]
    fn a_winding_fills_along_an_exponential() {
        let mut m = Stepper { blocked: true, ..quiet() };
        for _ in 0..(2.648e-3 / 1e-6) as usize {
            m.step(1e-6, 48.0, Some([0.1, 0.0]), true);
        }
        assert!((m.i[0] - 0.632 * 5.0847).abs() < 0.01, "{}", m.i[0]);
        for _ in 0..30_000 {
            m.step(1e-6, 48.0, Some([0.1, 0.0]), true);
        }
        assert!((m.i[0] - 5.0847).abs() < 0.005, "{}", m.i[0]);
    }

    #[test]
    fn own_sine_is_the_sine() {
        for k in -40_000..40_000 {
            let x = k as f64 * 0.0137;
            let ((s, c), (a, b)) = (sin_cos(x), x.sin_cos());
            assert!((s - a).abs() < 1e-13 && (c - b).abs() < 1e-13, "{x}: {s} {c}");
        }
    }

    /// 0.17 Nm/A x 2 A on 1e-5 kg m2 for 0.1 ms: 3.4 rad/s.
    #[test]
    fn current_across_the_rotor_turns_it() {
        let mut m = Stepper { henry: 1e6, i: [0.0, 2.0], ..quiet() };
        for _ in 0..1000 {
            m.step(1e-7, 48.0, Some([0.0, 0.0]), true);
        }
        assert!((m.w - 3.4).abs() < 0.01, "{}", m.w);
        // the same current along the rotor gives nothing
        let mut m = Stepper { henry: 1e6, i: [2.0, 0.0], ..quiet() };
        m.step(1e-7, 48.0, Some([0.0, 0.0]), true);
        assert!(m.w.abs() < 1e-3, "{}", m.w);
    }

    /// A rotor that turns with both windings shorted: what it loses is in the copper, the transistors and the field.
    #[test]
    fn no_energy_gets_lost() {
        let mut m = Stepper { w: 40.0, j: 1e-4, ..quiet() };
        for _ in 0..20_000 {
            m.step(1e-7, 48.0, Some([0.0, 0.0]), true);
        }
        let moved = 0.5 * m.j * (40.0 * 40.0 - m.w * m.w);
        let field = 0.5 * m.henry * (m.i[0].powi(2) + m.i[1].powi(2));
        let heat = m.joule * (0.9 + 0.044) / 0.9;
        assert!(moved > 0.005 && ((heat + field) / moved - 1.0).abs() < 0.005, "{moved} {heat} {field}");
    }

    /// 0.3 Nm of the brake against 0.2 Nm of weight holds, against 0.4 Nm it slips.
    #[test]
    fn a_brake_holds_what_it_can() {
        let run = |weight| {
            let mut m = Stepper { brake: 0.3, weight, ..quiet() };
            for _ in 0..10_000 {
                m.step(1e-5, 48.0, None, false);
            }
            m.q
        };
        assert!(run(0.2).abs() < 1e-9);
        assert!(run(0.4) < -1.0);
    }

    /// A shut brake with 0.02 rad of play: a weight rests at one end, a push of the motor against it stops at the other.
    #[test]
    fn a_shut_brake_leaves_its_play() {
        let mut m = Stepper { brake: 3.0, play: 0.02, weight: 0.1, henry: 1e9, ..quiet() };
        let mut run = |amps: f64| {
            m.i = [0.0, amps];
            for _ in 0..20_000 {
                m.step(5e-6, 48.0, Some([0.0, 0.0]), false);
            }
            m.q
        };
        assert!(run(0.0).abs() < 1e-6);
        let up = run(1.5); // 0.17 Nm/A x 1.5 A x cos(50 q)
        // the hit moves the disc by a hair
        assert!((up - 0.02).abs() < 2e-3, "{up}");
        let down = run(0.0);
        assert!(down.abs() < 2e-3, "{down}");
    }

    /// One signal alone never counts further than one.
    #[test]
    fn half_an_encoder_counts_one_forth_and_back() {
        let mut m = Stepper { half: true, start: 0, ..quiet() };
        let seen: std::collections::BTreeSet<i32> = (0..400)
            .map(|k| {
                m.q = k as f64 * 1e-3;
                m.count()
            })
            .collect();
        assert_eq!(seen.into_iter().collect::<Vec<_>>(), [0, 1]);
    }
}
