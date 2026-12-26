//! What the calibrator card C1 decides, without any register of a chip. The program for the chip is in `../chip`.
//!
//! [`card`] turns the numbers of the converters into voltages, forces and places and watches the nest, [`job`] talks to the sensor and pairs its raw numbers
//! with the reference, [`bus`] answers the control computer as a Modbus device. All registers stand in `../registers.csv`, all jobs in `../jobs.csv`.
#![cfg_attr(not(test), no_std)]

pub mod bus;
pub mod card;
pub mod job;

/// Version of the program in hundredths.
pub const VERSION: u16 = 100;

/// How a sensor shows its value: value and voltage or current at both ends of its range.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Output {
    pub kind: u8,
    pub variant: u8,
    /// nm for T1, mN for F1
    pub value: (i32, i32),
    /// uV at contact 3, or nA at contact 5
    pub shown: (i32, i32),
    pub loops: bool,
}

const fn output(kind: u8, variant: u8, value: (i32, i32), shown: (i32, i32), loops: bool) -> Output {
    Output { kind, variant, value, shown, loops }
}

/// Numbers of the kinds stand in `electronics/sensors.md`. The switches I1 and G1 are not here.
pub const OUTPUTS: [Output; 7] = [
    output(1, 30, (-5_000_000, 5_000_000), (0, 5_000_000), false),
    output(1, 25, (-5_000_000, 5_000_000), (4_000_000, 20_000_000), true),
    output(1, 60, (-25_000_000, 25_000_000), (4_000_000, 20_000_000), true),
    output(1, 100, (-35_000_000, 35_000_000), (0, 5_000_000), false),
    output(4, 1, (0, 44_000), (500_000, 4_500_000), false),
    output(4, 2, (0, 222_000), (500_000, 4_500_000), false),
    output(4, 3, (0, 890_000), (500_000, 4_500_000), false),
];

/// a x b / c, rounded, without running over.
pub fn part(a: i64, b: i64, c: i64) -> i64 {
    let p = a * b;
    (p + c.abs() / 2 * p.signum() * c.signum()) / c
}

impl Output {
    /// Value that a voltage or current stands for.
    pub fn value_of(&self, shown: i32) -> i32 {
        let (v, s) = (self.value, self.shown);
        (i64::from(v.0)
            + part(i64::from(shown) - i64::from(s.0), i64::from(v.1) - i64::from(v.0), i64::from(s.1) - i64::from(s.0)))
            as i32
    }

    pub fn shown_for(&self, value: i32) -> i32 {
        let (v, s) = (self.value, self.shown);
        (i64::from(s.0)
            + part(i64::from(value) - i64::from(v.0), i64::from(s.1) - i64::from(s.0), i64::from(v.1) - i64::from(v.0)))
            as i32
    }
}
