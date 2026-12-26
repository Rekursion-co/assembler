//! Three-phase motors with magnets on the rotor and one coil on every tooth: spindles and lift, pumps, fans, actuators.
//!
//! Textbook formulas (Hendershot and Miller, Design of Brushless Permanent-Magnet Machines). The flux of the magnets is
//! compared with a finite-element solution by another program, see design/Motors/proof.

use std::f64::consts::PI;

use super::{MU0, steel};

/// All lengths in m.
#[derive(Clone, Debug)]
pub struct Servo {
    pub slots: f64,
    pub poles: f64,
    pub bore: f64,   // radius of the stator bore
    pub flat: f64,   // from the middle to the flat face of a magnet block
    pub magnet: f64, // thickness of the block
    pub block: f64,  // width of the block
    pub split: f64,  // blocks side by side for one pole
    pub br: f64,     // T, at working temperature
    pub long: f64,   // stack
    pub tooth: f64,  // width
    pub deep: f64,   // slot
    pub yoke: f64,
    pub mouth: f64,  // slot opening
    pub tip: f64,    // thickness of the shoe
    pub turns: f64,  // on one tooth
    pub copper: f64, // m², one wire
    pub turn: f64,   // mean length of one turn
}

/// Part of the flux of a block goes to its neighbours of the other pole and not to the stator. The fields that Elmer
/// calculated for four motors give 0.87 to 0.93. Of two blocks side by side each has only one such neighbour.
const LEAKS: f64 = 0.10;

/// One working point.
#[derive(Clone, Copy, Debug, Default)]
pub struct Point {
    pub torque: f64,
    pub amps: f64, // peak of the sine in the wire to the drive
    pub volts: f64,
}

impl Servo {
    /// Pitch and distribution of the first wave of a winding with one coil on every tooth, by adding up the coils.
    pub fn winding(&self) -> f64 {
        let (q, p) = (self.slots as usize, self.poles / 2.0);
        let step = 2.0 * PI * p / self.slots;
        // every coil goes to the phase, and in the direction, that its flux is nearest to
        let mut sum = (0.0, 0.0);
        let mut n = 0.0;
        for k in 0..q {
            let a = (k as f64 * step).rem_euclid(2.0 * PI);
            for (centre, sign) in [(0.0, 1.0), (PI, -1.0)] {
                let d = (a - centre + PI).rem_euclid(2.0 * PI) - PI;
                if (-PI / 6.0 - 1e-9..PI / 6.0 - 1e-9).contains(&d) {
                    sum.0 += sign * a.cos();
                    sum.1 += sign * a.sin();
                    n += 1.0;
                }
            }
        }
        (sum.0 * sum.0 + sum.1 * sum.1).sqrt() / n * (step / 2.0).sin().abs()
    }

    /// Radius of the corners of the blocks, which come closest to the stator.
    pub fn corner(&self) -> f64 {
        self.flat.hypot(self.block / 2.0)
    }

    /// Flux density in the gap at the distance `v` from the middle of a block. The gap grows towards the middle of the
    /// block, and Carter's factor makes it longer for the slot openings.
    pub fn gap_field(&self, v: f64) -> f64 {
        let pitch = 2.0 * PI * self.bore / self.slots;
        let back = self.magnet / 1.05;
        let gap = self.bore - self.flat.hypot(v);
        let open = self.mouth / (gap + back);
        let carter = pitch / (pitch - open.powi(2) / (5.0 + open) * (gap + back));
        // on its way outwards the flux spreads
        let spread = (self.flat - self.magnet / 2.0) / self.bore;
        (1.0 - LEAKS / self.split) * self.br * back / (back + gap * carter * (1.0 + spread) / 2.0) * spread.sqrt()
    }

    /// The first wave of the flux density at the bore, and the flux of one pole for a metre of length.
    fn waves(&self) -> (f64, f64) {
        const N: usize = 40;
        let edge = (self.block / 2.0 / self.flat).atan();
        let (mut first, mut all) = (0.0, 0.0);
        for j in 0..self.split as usize {
            let middle = (j as f64 - (self.split - 1.0) / 2.0) * 2.0 * PI / self.poles / self.split;
            for i in 0..N {
                let a = edge * (2.0 * (i as f64 + 0.5) / N as f64 - 1.0);
                let b = self.gap_field(self.flat * a.tan()) * 2.0 * edge / N as f64;
                first += b * (self.poles / 2.0 * (a + middle)).cos();
                all += b * self.bore;
            }
        }
        (self.poles / PI * first, all)
    }

    /// Wb, peak flux linkage of one phase.
    pub fn link(&self) -> f64 {
        let per_pole = 2.0 * self.waves().0 * self.bore * self.long / (self.poles / 2.0);
        self.winding() * self.turns * self.slots / 3.0 * per_pole
    }

    pub fn ohm(&self, celsius: f64) -> f64 {
        1.724e-8 * (1.0 + 0.00393 * (celsius - 20.0)) * self.slots / 3.0 * self.turns * self.turn / self.copper
    }

    /// H of one phase at work: gap and slots.
    pub fn henry(&self) -> f64 {
        let n = self.turns;
        let coils = self.slots / 3.0;
        let pitch = 2.0 * PI * self.bore / self.slots;
        let gap = MU0 * pitch * self.long / (self.magnet / 1.05 + self.bore - (self.flat + self.corner()) / 2.0);
        let slot = 2.0 * PI * (self.bore + self.tip + self.deep / 2.0) / self.slots - self.tooth;
        let leak = 2.0 * MU0 * self.long * (self.deep / (3.0 * slot) + self.tip / self.mouth + 0.3);
        coils * n * n * (gap * 1.1 + leak)
    }

    /// Flux density in the teeth and in the yoke behind them, with the flux of the magnets alone.
    pub fn density(&self) -> (f64, f64) {
        let pitch = 2.0 * PI * self.bore / self.slots;
        let wide = 2.0 * (self.block / 2.0 / self.flat).atan() * self.bore * self.split;
        let flux = self.waves().1 * (pitch / wide).min(1.0) * self.long;
        (flux / (self.tooth * self.long * 0.96), self.waves().1 / 2.0 / (self.yoke * 0.96))
    }

    /// Nm for one ampere, peak of the sine.
    pub fn per_amp(&self) -> f64 {
        1.5 * self.poles / 2.0 * self.link()
    }

    /// W in the steel.
    pub fn iron(&self, rpm: f64, edge: f64) -> f64 {
        let f = self.poles / 2.0 * rpm / 60.0;
        let (tooth, yoke) = self.density();
        let long = self.long * 0.96 * 7650.0;
        let outer = self.bore + self.tip + self.deep + self.yoke;
        let teeth = self.slots * self.tooth * self.deep * long;
        let ring = PI * (outer.powi(2) - (outer - self.yoke).powi(2)) * long;
        edge * (teeth * steel::loss(tooth, f) + ring * steel::loss(yoke, f))
    }

    /// What the motor needs for this torque at the shaft: amperes (peak), volts of a phase (peak), and the loss in the
    /// copper and in the steel, W. The steel drags like a brake.
    pub fn at(&self, rpm: f64, torque: f64, celsius: f64, edge: f64) -> (f64, f64, f64, f64) {
        let turn = rpm * PI / 30.0;
        let w = self.poles / 2.0 * turn;
        let iron = self.iron(rpm, edge);
        let i = (torque + iron / turn) / self.per_amp();
        let r = self.ohm(celsius);
        (i, (r * i + w * self.link()).hypot(w * self.henry() * i), 1.5 * i * i * r, iron)
    }

    /// Largest torque at a speed, on a drive with this many volts and amperes (peak).
    pub fn best(&self, rpm: f64, supply: f64, amps: f64, celsius: f64, edge: f64) -> Point {
        let w = self.poles / 2.0 * rpm * PI / 30.0;
        let limit = supply / 3f64.sqrt() * 0.95;
        let (r, l, link) = (self.ohm(celsius), self.henry(), self.link());
        let drag = if rpm > 0.0 { self.iron(rpm, edge) / (rpm * PI / 30.0) } else { 0.0 };
        let volts = |i: f64| (r * i + w * link).hypot(w * l * i);
        let (mut low, mut high) = (0.0, amps);
        if volts(amps) > limit {
            for _ in 0..50 {
                let i = (low + high) / 2.0;
                if volts(i) > limit { high = i } else { low = i }
            }
        } else {
            low = amps;
        }
        Point { torque: (self.per_amp() * low - drag).max(0.0), amps: low, volts: volts(low) }
    }

    /// Lowest flux density inside the magnet, with the current pushing against it. Below the knee of the material it
    /// loses strength for good.
    pub fn weakest(&self, amps: f64) -> f64 {
        self.gap_field(0.0) - MU0 * self.turns * amps / (self.bore - self.flat + self.magnet / 1.05)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn winding_factors_are_those_of_the_tables() {
        let any = Servo {
            slots: 12.0,
            poles: 10.0,
            bore: 16.3e-3,
            flat: 15.2e-3,
            magnet: 3e-3,
            block: 7.8e-3,
            split: 1.0,
            br: 1.17,
            long: 0.045,
            tooth: 5.4e-3,
            deep: 9.3e-3,
            yoke: 3.4e-3,
            mouth: 2.8e-3,
            tip: 0.8e-3,
            turns: 12.0,
            copper: 0.8e-6,
            turn: 0.12,
        };
        for (slots, poles, want) in [(12.0, 10.0, 0.933), (9.0, 8.0, 0.945), (6.0, 4.0, 0.866), (12.0, 8.0, 0.866)] {
            let got = Servo { slots, poles, ..any.clone() }.winding();
            assert!((got - want).abs() < 0.002, "{slots} {poles}: {got}");
        }
    }
}
