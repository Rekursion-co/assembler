//! From the marks of a timer to the raw number.
//!
//! One timer counts the swings of a coil and gives a mark after every group of them. A second one writes down at which tick each mark came.
//! The first half of the marks is compared with the second half. That uses all marks, and the steps of the clock average out:
//! with 2 H marks the error of the time is about 0.41 tick / sqrt(H) over H groups.

//! The steps of the clock average out only when the marks fall on many different places between two ticks. A frequency that fits the clock too well would give
//! the same error every time, so each measurement takes another number of swings for a group.

/// Swings in a group, one number for each of eight measurements in turn, and marks for one coil.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Plan {
    pub swings: [u16; 8],
    pub marks: usize,
    /// Marks thrown away at the start, until the swing is steady.
    pub skip: usize,
}

/// I1 swings at 11 to 18 MHz, 16 marks take 25 to 45 us.
pub const METAL: Plan = Plan { swings: [22, 25, 27, 31, 22, 25, 27, 31], marks: 16, skip: 6 };
/// F1 swings at about 13 MHz, 48 marks take 230 us.
pub const FORCE: Plan = Plan { swings: [53, 56, 59, 61, 62, 64, 65, 67], marks: 48, skip: 4 };
/// Most marks of any plan, with those that are thrown away.
pub const MOST: usize = 52;

/// Fewest and most swings in 1 s that a sound coil can have. Outside of it the coil is broken, or the counter lost its input.
pub const LEAST_HZ: u64 = 4_000_000;
pub const MOST_HZ: u64 = 24_000_000;

/// Sum of all times from a mark to the one half a row later, in ticks of `clock` Hz. The timer has 16 bits and may go round between two marks once.
/// `turn` counts the measurements.
pub fn length(plan: Plan, turn: usize, clock: u32, marks: &[u16]) -> Option<u32> {
    let marks = marks.get(plan.skip..plan.skip + plan.marks)?;
    let ticks = u64::from(clock) * u64::from(plan.swings[turn % 8]);
    let half = plan.marks / 2;
    let (mut at, mut sum) = (0i64, 0i64);
    for (i, m) in marks.iter().enumerate() {
        if i > 0 {
            let step = u64::from(m.wrapping_sub(marks[i - 1]));
            if step * MOST_HZ < ticks || step * LEAST_HZ > ticks {
                return None;
            }
            at += step as i64;
        }
        sum += if i < half { -at } else { at };
    }
    u32::try_from(sum).ok()
}

/// Difference of two inductances in 0.1 ppm of their size. The inductance goes with the square of the time: ln(La / Lb) = 2 ln(ta / tb), and near 1 that is 4 (ta - tb) / (ta + tb).
pub fn raw(a: u32, b: u32) -> i32 {
    let (a, b) = (i64::from(a), i64::from(b));
    let (up, down) = ((a - b) * 40_000_000, (a + b).max(1));
    ((up + down / 2 * up.signum()) / down) as i32
}

#[cfg(test)]
mod tests {
    use super::*;

    const CLOCK: u32 = 64_000_000;

    fn marks(plan: Plan, turn: usize, hz: f64, start: f64) -> [u16; MOST] {
        let group = f64::from(plan.swings[turn % 8]) * f64::from(CLOCK) / hz;
        core::array::from_fn(|i| ((start + i as f64 * group) as u64 % 65536) as u16)
    }

    /// Highest and mean square error of the running mean, in ppm. For steel at 1.6 mm the raw number of I1 moves by 50,000 ppm for 1 mm,
    /// for F1 by 12,000 to 23,000 ppm for the full force.
    #[test]
    fn small_differences_are_seen() {
        for (plan, mean, hz, most, usual) in [(METAL, 4, 11.5e6, 2000.0, 250.0), (FORCE, 8, 13.0e6, 120.0, 15.0)] {
            let (mut worst, mut square) = (0.0f64, 0.0);
            for k in 0..1000 {
                let ppm = 20.0 * k as f64;
                let start = 60_000.0 + 0.137 * k as f64; // the timer goes round in the middle
                let one = |turn: usize| {
                    let a = length(plan, turn, CLOCK, &marks(plan, turn, hz, start)).unwrap();
                    let b =
                        length(plan, turn, CLOCK, &marks(plan, turn, hz * (1.0 + ppm * 0.5e-6), start * 0.77)).unwrap();
                    f64::from(raw(a, b)) / 10.0
                };
                let error = (0..mean).map(one).sum::<f64>() / mean as f64 - 2e6 * (ppm * 0.5e-6).ln_1p();
                worst = worst.max(error.abs());
                square += error * error / 1000.0;
            }
            assert!(worst < most && square.sqrt() < usual, "{plan:?}: {worst} ppm, usually {} ppm", square.sqrt());
        }
    }

    #[test]
    fn a_dead_coil_is_noticed() {
        let mut m = marks(FORCE, 0, 13e6, 0.0);
        assert!(length(FORCE, 0, CLOCK, &m).is_some());
        m[20] = m[19];
        assert_eq!(length(FORCE, 0, CLOCK, &m), None);
        assert_eq!(length(FORCE, 0, CLOCK, &[0; MOST]), None);
        assert_eq!(length(FORCE, 0, CLOCK, &m[..30]), None, "too few marks");
        assert_eq!(length(METAL, 0, CLOCK, &marks(METAL, 0, 40e6, 0.0)), None, "too fast");
        assert_eq!(length(METAL, 0, CLOCK, &marks(METAL, 0, 3e6, 0.0)), None, "too slow");
    }

    #[test]
    fn changed_over_is_the_other_sign() {
        assert_eq!(raw(1000, 900), -raw(900, 1000));
        assert_eq!(raw(5, 5), 0);
        assert_eq!(raw(u32::MAX, 0), 40_000_000);
    }
}
