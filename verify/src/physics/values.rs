//! The physical values of physics/parameters.csv.

use std::collections::HashMap;

use crate::table::{Design, Rows};

#[derive(Clone)]
pub struct Values {
    v: HashMap<String, f64>,
    pub lines: Rows,
}

impl Values {
    /// case: likely, or bad with every value at its unfavourable end.
    pub fn new(d: &Design, case: &str) -> Values {
        let lines = d.rows("../physics/parameters.csv");
        let v = (lines.iter())
            .map(|r| (r["name"].to_string(), r.f(if case == "bad" { &r["worse"] } else { "likely" })))
            .collect();
        Values { v, lines }
    }

    pub fn get(&self, name: &str) -> f64 {
        *self.v.get(name).unwrap_or_else(|| panic!("no value {name} in physics/parameters.csv"))
    }

    pub fn set(&mut self, name: &str, value: f64) {
        self.get(name);
        self.v.insert(name.into(), value);
    }

    /// The same values with one changed.
    pub fn with(&self, name: &str, value: f64) -> Values {
        let mut p = self.clone();
        p.set(name, value);
        p
    }

    /// Every value drawn between its lowest and highest, most often near the likely one. only: draw this one alone.
    pub fn draw(&self, dice: &mut Dice, only: Option<&str>) -> Values {
        let mut p = self.clone();
        for r in self.lines.iter() {
            let (a, m, b) = (r.f("low"), r.f("likely"), r.f("high"));
            let roll = dice.triangle(a, m, b); // always, so that the draws of the others stay the same
            if b > a && only.is_none_or(|n| n == &r["name"]) {
                p.v.insert(r["name"].into(), roll);
            }
        }
        p
    }
}

/// Random numbers that are the same in every run (xorshift64*).
pub struct Dice(u64);

impl Dice {
    pub fn new(seed: u64) -> Dice {
        Dice(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1)
    }

    /// Between 0 and 1.
    pub fn roll(&mut self) -> f64 {
        self.0 ^= self.0 >> 12;
        self.0 ^= self.0 << 25;
        self.0 ^= self.0 >> 27;
        (self.0.wrapping_mul(0x2545_F491_4F6C_DD1D) >> 11) as f64 / (1u64 << 53) as f64
    }

    /// Evenly between two ends.
    pub fn between(&mut self, a: f64, b: f64) -> f64 {
        a + (b - a) * self.roll()
    }

    /// Mean 0, standard deviation 1 (Box and Muller).
    pub fn normal(&mut self) -> f64 {
        (-2.0 * (1.0 - self.roll()).ln()).sqrt() * (std::f64::consts::TAU * self.roll()).cos()
    }

    pub fn triangle(&mut self, a: f64, m: f64, b: f64) -> f64 {
        let u = self.roll();
        if b <= a {
            return m;
        }
        let peak = (m - a) / (b - a);
        if u < peak { a + (u * (b - a) * (m - a)).sqrt() } else { b - ((1.0 - u) * (b - a) * (b - m)).sqrt() }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_dice_are_fair() {
        let mut d = Dice::new(1);
        let v: Vec<f64> = (0..200_000).map(|_| d.triangle(1.0, 2.0, 6.0)).collect();
        assert!(v.iter().all(|x| (1.0..=6.0).contains(x)));
        let mean = v.iter().sum::<f64>() / v.len() as f64;
        assert!((mean - 3.0).abs() < 0.01, "{mean}"); // (a + m + b) / 3
    }

    #[test]
    fn every_likely_value_lies_between_its_ends() {
        for r in Values::new(&Design::here(), "likely").lines.iter() {
            assert!(r.f("low") <= r.f("likely") && r.f("likely") <= r.f("high"), "{}", &r["name"]);
            assert!(["low", "high"].contains(&&r["worse"]) && !r["source"].is_empty(), "{}", &r["name"]);
        }
    }
}
