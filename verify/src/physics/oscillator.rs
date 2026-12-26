//! An inverter that swings with a coil: the circuit of I1 and F1 in time, step by step.
//!
//! Colpitts with an unbuffered inverter: coil between input and output, a capacitor from each to 0 V, a resistor behind the output. The coil also sets the working point.
//! Transistors by the square law: W. Shockley (1952), as in every book on MOS circuits. The second coil hangs on the open contact of the switch and couples by its field.
//! Integrated with the method of Runge and Kutta, fourth order. SI units.

use std::f64::consts::PI;

#[derive(Clone, Copy, Debug)]
pub struct Circuit {
    /// supply of the inverter
    pub volts: f64,
    /// both transistors of the inverter: A/V2, threshold
    pub beta: f64,
    pub threshold: f64,
    /// capacitance at the output of the inverter with the pin of the processor
    pub load: f64,
    pub resistor: f64,
    /// input side and output side
    pub caps: (f64, f64),
    /// the coil at work: inductance, resistance with switch
    pub coil: (f64, f64),
    /// the other one: inductance, resistance, mutual inductance, capacitance of the open contact
    pub other: (f64, f64, f64, f64),
}

#[derive(Clone, Copy, Debug)]
pub struct Swing {
    pub hz: f64,
    /// time until the frequency stays within 100 ppm
    pub start: f64,
    /// mean current from the supply
    pub amps: f64,
    /// lowest and highest voltage at the output of the inverter
    pub low: f64,
    pub high: f64,
    /// share of the time above half of the supply
    pub duty: f64,
}

/// input, output side of the coil, output of the inverter, open contact; currents of both coils
type State = [f64; 6];

impl Circuit {
    /// Current out of the upper and into the lower transistor.
    fn inverter(&self, a: f64, y: f64) -> (f64, f64) {
        let one = |gate: f64, across: f64| {
            let over = gate - self.threshold;
            if over <= 0.0 {
                0.0
            } else if across < over {
                self.beta * (over * across - across * across / 2.0)
            } else {
                self.beta * over * over / 2.0
            }
        };
        (one(self.volts - a, self.volts - y), one(a, y))
    }

    fn slope(&self, s: &State) -> State {
        let [a, x, y, b, i, j] = *s;
        let (up, down) = self.inverter(a, y);
        let through = (y - x) / self.resistor;
        let (l, r) = self.coil;
        let (l2, r2, m, open) = self.other;
        // both coils begin at the output side and end at the input
        let (u, v) = (x - a - r * i, b - a - r2 * j);
        let det = l * l2 - m * m;
        // the open contact: b floats behind a small capacitor from x
        let dx = (through - i - j) / self.caps.1;
        let da = (i + j) / self.caps.0;
        let db = dx - j / open;
        [da, dx, (up - down - through) / self.load, db, (l2 * u - m * v) / det, (l * v - m * u) / det]
    }

    /// Lets it start from rest with a push of 1 mV, for `time` seconds. None: it dies out, or stays below a tenth of the supply.
    pub fn run(&self, time: f64) -> Option<Swing> {
        let (l, _) = self.coil;
        let c = self.caps.0 * self.caps.1 / (self.caps.0 + self.caps.1);
        let period = 2.0 * PI * (l * c).sqrt();
        // short enough for the output of the inverter and for the open contact
        let quick = 0.6 * self.load / (self.beta * self.volts + 1.0 / self.resistor);
        let dt = (period / 600.0).min(quick).min(0.3 * (self.other.0 * self.other.3).sqrt());
        let half = self.volts / 2.0;
        let mut s: State = [half + 1e-3, half, half, half, 0.0, 0.0];
        let steps = (time / dt) as usize;
        let mut marks: Vec<f64> = vec![];
        let (mut charge, mut above, mut count) = (0.0, 0usize, 0usize);
        let (mut low, mut high) = (f64::MAX, f64::MIN);
        for n in 0..steps {
            let old = s[2];
            let k1 = self.slope(&s);
            let at = |k: &State, h: f64| -> State { std::array::from_fn(|q| s[q] + h * k[q]) };
            let k2 = self.slope(&at(&k1, dt / 2.0));
            let k3 = self.slope(&at(&k2, dt / 2.0));
            let k4 = self.slope(&at(&k3, dt));
            s = std::array::from_fn(|q| s[q] + dt / 6.0 * (k1[q] + 2.0 * k2[q] + 2.0 * k3[q] + k4[q]));
            if old < half && s[2] >= half {
                marks.push((n as f64 + (half - old) / (s[2] - old)) * dt);
            }
            if n > steps * 3 / 4 {
                charge += self.inverter(s[0], s[2]).0 * dt;
                above += usize::from(s[2] > half);
                count += 1;
                low = low.min(s[2]);
                high = high.max(s[2]);
            }
        }
        if high - low < 0.1 * self.volts || marks.len() < 40 {
            return None;
        }
        let n = marks.len();
        let last = n * 3 / 4;
        let hz = (n - 1 - last) as f64 / (marks[n - 1] - marks[last]);
        let late = (4..n).rev().find(|i| ((marks[*i] - marks[*i - 4]) * hz / 4.0 - 1.0).abs() > 1e-4);
        Some(Swing {
            hz,
            start: late.map_or(0.0, |i| marks[i]),
            amps: charge / (count as f64 * dt),
            low,
            high,
            duty: above as f64 / count as f64,
        })
    }

    /// Steepness that both transistors need together for the swing to grow, by the rule of Barkhausen for small signals, and the steepness that they have.
    /// H from the output of the inverter to its input behind resistor, capacitor, coil, capacitor has to turn by half a round and be larger than 1 / gain.
    pub fn margin(&self) -> f64 {
        let l = self.coil;
        let (c1, c2) = self.caps;
        let steep = 2.0 * self.beta * (self.volts / 2.0 - self.threshold);
        // complex numbers as pairs
        let mul = |a: (f64, f64), b: (f64, f64)| (a.0 * b.0 - a.1 * b.1, a.0 * b.1 + a.1 * b.0);
        let div = |a: (f64, f64), b: (f64, f64)| {
            let d = b.0 * b.0 + b.1 * b.1;
            ((a.0 * b.0 + a.1 * b.1) / d, (a.1 * b.0 - a.0 * b.1) / d)
        };
        // current into the output node over voltage at the input
        let need = |w: f64| {
            let arm = (l.1, w * l.0 - 1.0 / (w * c1)); // coil and first capacitor in a row
            let y = div((1.0, 0.0), arm);
            let y = (y.0, y.1 + w * c2);
            let z = div((1.0, 0.0), y);
            let front = (z.0 + self.resistor, z.1);
            // voltage at x for a voltage at y, then at the input
            let x = div(z, front);
            let a = mul(x, div((0.0, -1.0 / (w * c1)), arm));
            // admittance that the output sees
            let own = div((1.0, 0.0), front);
            let own = (own.0, own.1 + w * self.load);
            div(own, a)
        };
        let c = c1 * c2 / (c1 + c2);
        let w0 = 1.0 / (l.0 * c).sqrt();
        // where the turn is exactly half a round the needed steepness is real and negative
        let mut best = f64::MAX;
        let mut old = need(0.5 * w0);
        for i in 1..=3000 {
            let now = need(w0 * (0.5 + i as f64 * 5e-4));
            if old.1.signum() != now.1.signum() && now.0 < 0.0 {
                best = best.min(-now.0);
            }
            old = now;
        }
        steep / best
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn plain(l: f64, r: f64) -> Circuit {
        Circuit {
            volts: 3.3,
            beta: 0.025,
            threshold: 0.7,
            load: 12e-12,
            resistor: 1000.0,
            caps: (470e-12, 470e-12),
            coil: (l, r),
            other: (1e-6, 5.0, 0.0, 1e-13),
        }
    }

    /// With a weak drive the frequency is that of coil and capacitors: 1 / (2 pi sqrt(L C)), Colpitts 1918.
    #[test]
    fn frequency_of_coil_and_capacitors() {
        for l in [0.6e-6, 2.0e-6] {
            let c = plain(l, 0.5);
            let s = c.run(60e-6).unwrap();
            let want = 1.0 / (2.0 * PI * (l * 235e-12).sqrt());
            assert!((s.hz / want - 1.0).abs() < 0.004, "{} instead of {want}", s.hz);
        }
    }

    /// Below the steepness of `margin` it must die out, above it must grow.
    #[test]
    fn starts_only_with_enough_steepness() {
        for (l, r) in [(0.6e-6, 3.0), (2.0e-6, 6.0)] {
            let mut c = plain(l, r);
            c.resistor = 100.0;
            c.beta /= c.margin(); // now exactly enough
            let weak = Circuit { beta: c.beta * 0.85, ..c };
            let strong = Circuit { beta: c.beta * 1.4, ..c };
            assert!(weak.run(150e-6).is_none(), "{l} {r}");
            assert!(strong.run(400e-6).is_some(), "{l} {r}");
        }
    }

    /// The inverter of the sensors swings nearly from rail to rail.
    #[test]
    fn current_and_levels() {
        let s = Circuit { resistor: 100.0, ..plain(2.1e-6, 4.0) }.run(60e-6).unwrap();
        assert!(s.low < 0.6 && s.high > 2.7, "{s:?}");
        assert!((0.4..0.6).contains(&s.duty), "{s:?}");
        assert!((1e-3..20e-3).contains(&s.amps), "{s:?}");
    }
}
