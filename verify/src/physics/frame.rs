//! The steel frame: every machine that starts or stops pushes it, and all other machines stand on it.
//!
//! The frame calculation (design/data/frame_modes.csv and frame_sway.csv) gives the slowest swing in each direction and
//! how far every machine moves in the worst rhythm. This file fits one swing for each direction to it and then plays the
//! real forces of all axes against it.

use std::collections::{BTreeMap, HashMap};
use std::f64::consts::PI;

use super::values::Values;
use crate::table::{Design, Row};

const RHYTHM: f64 = 4.0; // frame_sway.csv counts four times the steady push: start and stop in the worst rhythm

pub struct Frame {
    shape: [Vec<f64>; 2], // for each machine in x and in y: its give in mm for one newton is the product of both places
    w: [f64; 2],
    damp: f64,
    pub q: [f64; 2],
    v: [f64; 2],
    a: [f64; 2],
    pub top: [f64; 2],
}

impl Frame {
    /// joints: soft, middle or stiff, as in the frame calculation. Soft is the unfavourable end.
    pub fn new(d: &Design, machines: &[String], p: &Values, joints: &str) -> Frame {
        let modes = d.rows("data/frame_modes.csv");
        let sway = d.rows("data/frame_sway.csv");
        let table: Vec<&Row> = sway.iter().filter(|r| &r["joints"] == joints).collect();
        let mut own: HashMap<&str, HashMap<&str, f64>> = HashMap::new(); // first the machines that swing themselves most
        for r in table.iter().filter(|r| r["moved_by"] == r["machine"]) {
            let give = (r.f("moves_mm") / RHYTHM / r.f("push_N")).sqrt();
            own.entry(&r["machine"]).or_default().insert(&r["along"], give);
        }
        let push: HashMap<&str, f64> = table.iter().map(|r| (&r["shaken_by"], r.f("push_N"))).collect();
        let (mut shape, mut w) = ([vec![], vec![]], [0.0; 2]);
        for (i, dir) in ["x", "y"].into_iter().enumerate() {
            let first = modes.iter().find(|r| &r["joints"] == joints && r.f(&format!("share_{dir}")) > 0.5);
            w[i] = 2.0 * PI * first.expect("a swing of the frame").f("Hz");
            let mut k: BTreeMap<&str, f64> = own.iter().filter_map(|(m, v)| Some((*m, *v.get(dir)?))).collect();
            for r in &table {
                let j = &r["moved_by"];
                if &r["along"] != dir || k.contains_key(&r["machine"]) || !push.contains_key(j) {
                    continue;
                }
                // a pusher without a line of its own in this direction gives way as much as in the other one
                let Some(v) = own.get(j) else { continue };
                let f = v.get(dir).copied().unwrap_or_else(|| v.values().fold(0.0, |a, b| f64::max(a, *b)));
                if f > 0.0 {
                    k.insert(&r["machine"], r.f("moves_mm") / RHYTHM / push[j] / f);
                }
            }
            let mut all: Vec<f64> = k.values().copied().collect();
            all.sort_by(f64::total_cmp);
            let middle = all[all.len() / 2];
            // the four racks of N02 are one machine for the program: its softest place counts
            let of = |m: &String| {
                let same = |n: &&str| *n == m || (m == "N02" && n.starts_with("N02-"));
                k.iter().filter(|(n, _)| same(n)).map(|x| *x.1).reduce(f64::max).unwrap_or(middle)
            };
            shape[i] = machines.iter().map(of).collect();
        }
        Frame { shape, w, damp: p.get("frame.damping"), q: [0.0; 2], v: [0.0; 2], a: [0.0; 2], top: [0.0; 2] }
    }

    /// force: N of every machine, in x and in y, at this moment.
    pub fn step(&mut self, force: &[Vec<f64>; 2], dt: f64) {
        for (i, all) in force.iter().enumerate() {
            let f: f64 = self.shape[i].iter().zip(all).map(|(s, n)| s * n).sum();
            let (q, v, w) = (self.q[i], self.v[i], self.w[i]);
            self.a[i] = w * w * (f - q) - 2.0 * self.damp * w * v;
            self.v[i] += dt * self.a[i];
            self.q[i] += dt * self.v[i];
            self.top[i] = self.top[i].max(self.q[i].abs());
        }
    }

    /// How hard the place of a machine is shaken now, mm/s².
    pub fn shakes(&self, m: usize) -> f64 {
        (self.shape[0][m] * self.a[0]).hypot(self.shape[1][m] * self.a[1])
    }

    /// Largest way of the place of a machine so far, mm.
    pub fn moved(&self, m: usize) -> f64 {
        (self.shape[0][m] * self.top[0]).hypot(self.shape[1][m] * self.top[1])
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_push_moves_the_frame_twice_as_far_as_it_holds() {
        let mut p = Values::new(&Design::here(), "likely");
        p.set("frame.damping", 0.0);
        let names = vec!["N18".to_string()];
        let mut f = Frame::new(&Design::here(), &names, &p, "soft");
        let give = f.shape[0][0];
        (0..20_000).for_each(|_| f.step(&[vec![10.0], vec![0.0]], 0.0005));
        assert!((f.top[0] / (give * 10.0) - 2.0).abs() < 0.01, "{}", f.top[0] / (give * 10.0));
    }
}
