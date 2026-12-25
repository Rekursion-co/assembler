//! How sure is it that every motor can do its work? Many of the values are not measured. This file draws all of them two
//! thousand times between their lowest and highest value and counts how often a motor is too weak for one of its moves.
//! It also tells which unknown value matters most for each axis, so that the trials can begin there.

use std::collections::BTreeMap;
use std::f64::consts::PI;

use super::Case;
use super::events::fastest;
use super::motors::{G, Motors, efficiency, falling};
use super::plan::Plan;
use super::values::{Dice, Values};

pub const DRAWS: usize = 2000;
const ALONE: usize = 200;

pub struct Margin {
    pub axis: String,
    pub likely: f64,   // torque that the motor can give over the torque that its hardest move needs
    pub low: f64,      // only one draw in twenty is worse
    pub weak_pct: f64, // draws in which the motor is too weak
    pub matters: String,
    pub trial: String,
}

/// Shares of the hardest move at which the torque is looked at: share of time, of the speed, of the acceleration, and what is left of the way.
fn moments() -> Vec<[f64; 3]> {
    (0..25)
        .map(|i| {
            let u = 0.02 + 0.96 * i as f64 / 24.0;
            let speed = 30.0 * u * u * (1.0 - u).powi(2);
            let acc = 60.0 * u - 180.0 * u * u + 120.0 * u.powi(3);
            let left = 1.0 - (10.0 * u.powi(3) - 15.0 * u.powi(4) + 6.0 * u.powi(5));
            [speed, acc, left]
        })
        .collect()
}

/// For each axis and each draw the margin.
fn need(plan: &Plan, m: &Motors, draws: &[Values]) -> BTreeMap<String, Vec<f64>> {
    let mut out: BTreeMap<String, Vec<f64>> = BTreeMap::new();
    let moments = moments();
    for ((i, up), t) in fastest(plan, m) {
        let x = &m.all[i];
        let way = (t.to - t.from).abs() / x.counts;
        let sec = t.seconds.max(0.02);
        let lift = if up { x.weight } else { -x.weight };
        let push = x.force * x.per_rad;
        let margin = draws.iter().map(|p| {
            let eta = efficiency(&x.gearing, p);
            let rub = p.get("motor.drag_share") * x.rated_still;
            let slide = if x.turns || x.dir == 'f' {
                0.0
            } else {
                (p.get("guide.friction") * x.kg * G + p.get("guide.drag") / x.ganged) * x.per_rad
            };
            let share = p.get("motor.torque_share");
            let at = |[speed, acc, left]: &[f64; 3]| {
                let rpm = way / sec * speed * 30.0 / PI;
                let press = if x.zone > 1e8 || way * left < x.zone { push } else { 0.0 };
                let torque = x.j * way / (sec * sec) * acc + rub + (slide + lift + press) / eta;
                falling(rpm, &x.points) * share / torque.max(rub).max(1e-9)
            };
            moments.iter().map(at).fold(f64::INFINITY, f64::min)
        });
        let margin: Vec<f64> = margin.collect();
        out.entry(x.axis.clone())
            .and_modify(|have| have.iter_mut().zip(&margin).for_each(|(a, b)| *a = a.min(*b)))
            .or_insert(margin);
    }
    out
}

/// Weakest axis first.
pub fn all(c: &Case) -> Vec<Margin> {
    let (plan, p, m) = (&c.plan, &c.p, c.motors());
    let draw = |seed: u64, n: usize, only: Option<&str>| {
        let mut dice = Dice::new(seed);
        (0..n).map(|_| p.draw(&mut dice, only)).collect::<Vec<Values>>()
    };
    let parts = ["guide", "screw", "fine_screw", "gearbox", "worm", "belt", "motor"];
    let names: Vec<&str> =
        p.lines.iter().map(|r| &r["name"]).filter(|n| parts.contains(&n.split('.').next().unwrap())).collect();
    let (whole, alone) = std::thread::scope(|s| {
        let whole = s.spawn(|| need(plan, &m, &draw(1, DRAWS, None)));
        let (m, draw) = (&m, &draw);
        let alone: Vec<_> = names.iter().map(|n| s.spawn(move || need(plan, m, &draw(2, ALONE, Some(n))))).collect();
        (whole.join().unwrap(), alone.into_iter().map(|t| t.join().unwrap()).collect::<Vec<_>>())
    });
    let spread = |v: &[f64]| v.iter().fold(0.0f64, |a, b| a.max(*b)) - v.iter().fold(f64::INFINITY, |a, b| a.min(*b));
    let one = |(axis, mut v): (String, Vec<f64>)| {
        v.sort_by(f64::total_cmp);
        let k =
            (0..names.len()).max_by(|a, b| spread(&alone[*a][&axis]).total_cmp(&spread(&alone[*b][&axis]))).unwrap();
        let line = p.lines.iter().find(|r| &r["name"] == names[k]).unwrap();
        Margin {
            likely: v[v.len() / 2],
            low: v[v.len() / 20],
            weak_pct: 100.0 * v.iter().filter(|x| **x < 1.0).count() as f64 / v.len() as f64,
            matters: names[k].into(),
            trial: line["measure"].into(),
            axis,
        }
    };
    let mut out: Vec<Margin> = whole.into_iter().map(one).collect();
    out.sort_by(|a, b| a.low.total_cmp(&b.low));
    out
}
