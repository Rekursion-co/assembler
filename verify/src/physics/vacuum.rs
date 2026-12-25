//! Vacuum: small pumps, a tank behind a check valve, the valve, and cups that let some air in.

use super::values::Values;

const AIR: f64 = 101.3; // kPa
const TANK: f64 = 0.3; // L, design/Electrical/vacuum.csv
const PUMP: f64 = 6.0; // L/min of free air at no load, data sheet of the ZR BL
const DEEP: f64 = 86.7; // kPa below the air outside, its deepest vacuum

/// One machine. Pressures in kPa below the air outside.
pub struct Vacuum {
    pub machine: String,
    pub tank: f64,
    pub cup: f64,
    leak: f64,         // L/min of free air at 60 kPa
    cups: f64,         // L
    pub torn: f64,     // times the usual leak, for planted faults
    pub held: f64,     // s that the machine moved with a piece on it
    pub least: f64,    // vacuum in this time
    pub dropped: bool, // something hung on the cups when the power went
}

impl Vacuum {
    pub fn new(machine: &str, p: &Values) -> Vacuum {
        Vacuum {
            machine: machine.into(),
            tank: 0.0,
            cup: 0.0,
            leak: p.get("vacuum.leak_L_min"),
            cups: p.get("vacuum.cup_cm3") / 1000.0,
            torn: 1.0,
            held: 0.0,
            least: 99.0,
            dropped: false,
        }
    }

    /// moves: the machine carries the piece about.
    pub fn step(&mut self, dt: f64, pumps: usize, valve: bool, moves: bool) {
        if pumps == 0 && self.tank < 0.01 && self.cup < 0.01 {
            return;
        }
        let draw = pumps as f64 * PUMP * (1.0 - self.tank / DEEP).max(0.0) / 60.0; // L/s of free air
        self.tank += dt * draw * AIR / TANK;
        if valve {
            let both = (self.tank * TANK + self.cup * self.cups) / (TANK + self.cups); // they share their vacuum at once
            let leak = self.leak * self.torn / 60.0 * (both.max(0.0) / 60.0).sqrt();
            self.tank = (both - dt * leak * AIR / (TANK + self.cups)).max(0.0);
            self.cup = self.tank;
            if moves {
                self.held += dt;
                self.least = self.least.min(self.cup);
            }
        } else {
            self.cup = 0.0;
        }
    }

    /// The mains is gone: the pumps stand and the spring of the valve shuts the tank off and lets air into the cups.
    pub fn fall(&mut self) {
        self.dropped |= self.cup > 5.0;
        self.cup = 0.0;
    }

    /// The sensor gives 1 to 5 V from no vacuum to a full one, in millivolts.
    pub fn shows(&self) -> f64 {
        1000.0 + 4000.0 * self.cup / AIR
    }
}

/// The leak at 60 kPa, L/min, at which the pumps still reach this level.
pub fn largest_leak(level: f64, pumps: f64) -> f64 {
    pumps * PUMP * (1.0 - level / DEEP) * (60.0 / level).sqrt()
}

/// Seconds until the tank alone has lost its vacuum from start to least, both in kPa.
pub fn holds_for(p: &Values, start: f64, least: f64) -> f64 {
    let leak = p.get("vacuum.leak_L_min") / 60.0 * AIR / (TANK + p.get("vacuum.cup_cm3") / 1000.0) / 60f64.sqrt();
    2.0 * (start.sqrt() - least.sqrt()) / leak
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::table::Design;

    #[test]
    fn pump_and_leak_find_their_balance() {
        let p = Values::new(&Design::here(), "likely");
        let mut v = Vacuum::new("test", &p);
        (0..60_000).for_each(|_| v.step(0.01, 1, true, true));
        // there the pump draws as much as leaks in
        assert!((largest_leak(v.cup, 1.0) - p.get("vacuum.leak_L_min")).abs() < 0.01, "{}", v.cup);
    }

    #[test]
    fn a_tank_without_pump_empties_as_calculated() {
        let p = Values::new(&Design::here(), "likely");
        let mut v = Vacuum::new("test", &p);
        (v.tank, v.cup) = (70.0, 70.0);
        let time = holds_for(&p, 70.0, 58.0);
        (0..(time / 0.001) as usize).for_each(|_| v.step(0.001, 0, true, true));
        assert!((v.cup - 58.0).abs() < 0.1, "{} after {time} s", v.cup);
    }

    #[test]
    fn a_power_cut_lets_go() {
        let p = Values::new(&Design::here(), "likely");
        let mut v = Vacuum::new("test", &p);
        (0..3000).for_each(|_| v.step(0.01, 1, true, true));
        v.fall();
        assert!(v.dropped && v.cup == 0.0);
    }
}
