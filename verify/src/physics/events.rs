//! A stop and a power cut at the worst moment: every axis at its highest speed, all at once.

use std::collections::BTreeMap;

use super::Case;
use super::motors::Motors;
use super::plan::Plan;

#[derive(Clone, Copy, Debug)]
pub struct Fastest {
    pub speed: f64,
    pub from: f64, // counts
    pub to: f64,
    pub seconds: f64,
    pub limits: [f64; 2], // mm or degrees
}

/// For every motor its fastest move up and down of all lists that the real machine runs.
pub fn fastest(plan: &Plan, m: &Motors) -> BTreeMap<(usize, bool), Fastest> {
    let at: BTreeMap<&str, usize> = m.all.iter().enumerate().map(|(i, x)| (x.name.as_str(), i)).collect();
    let mut best: BTreeMap<(usize, bool), Fastest> = BTreeMap::new();
    for c in plan.machines.values() {
        let jobs = std::iter::once("nominal").chain(c.products.iter().map(String::as_str));
        for moves in jobs.filter_map(|j| c.moves.get(j)) {
            let mut place: BTreeMap<&str, f64> = BTreeMap::new();
            for q in moves {
                for (a, z) in &q.to {
                    let x = &c.axes[a];
                    let start = if x.feed { 0.0 } else { *place.get(a.as_str()).unwrap_or(&0.0) };
                    let speed = 1.875 * (z - start).abs() / q.seconds.max(0.02);
                    for d in x.drives.iter().filter(|_| x.servo) {
                        let k = (at[d.as_str()], *z > start);
                        if best.get(&k).map_or(speed > 0.0, |b| speed > b.speed) {
                            let (from, to) = (start * x.per_mm, z * x.per_mm);
                            best.insert(k, Fastest { speed, from, to, seconds: q.seconds, limits: x.limits });
                        }
                    }
                    place.insert(a, *z);
                }
            }
        }
    }
    best
}

pub struct Ran {
    pub axis: String,
    pub turns: bool,
    pub up: bool,
    pub runs: f64,    // mm or degrees after the event
    pub beyond: f64,  // behind the end of its travel
    pub seconds: f64, // until it stands
    pub hangs: bool,  // carries a weight
}

pub struct Event {
    pub axes: Vec<Ran>,
    pub volts: Vec<(String, bool, f64)>, // circuit, servo, highest voltage of its supply
    pub burnt: f64,                      // J in the resistor that takes most
}

/// Every motor is in the middle of its fastest move when the stop comes, or the power cut.
pub fn halfway(c: &Case, up: bool, cut: bool) -> Event {
    let (mut d, p) = (c.drives(), &c.p);
    let best = fastest(&c.plan, &d.m);
    let n = d.s.len();
    (0..n).for_each(|i| d.power(i, true));
    (0..40).for_each(|_| d.step(0.01));
    let moves: Vec<(usize, Fastest)> = (0..n).filter_map(|i| Some((i, *best.get(&(i, up))?))).collect();
    let longest = moves.iter().map(|m| m.1.seconds).fold(0.0, f64::max);
    moves.iter().for_each(|(i, t)| d.place(*i, t.from / d.m.all[*i].counts));
    let begin = d.now;
    let mut waits = moves.clone();
    while d.now < begin + longest / 2.0 - 1e-6 {
        // all are halfway at the same moment
        waits.retain(|(i, t)| {
            let go = d.now >= begin + (longest - t.seconds) / 2.0 - 1e-6;
            if go {
                d.go(*i, t.to / d.m.all[*i].counts, t.seconds);
            }
            !go
        });
        d.step(0.01);
    }
    let at: Vec<(f64, f64)> = d.s.iter().map(|s| (s.at, s.speed)).collect();
    let t0 = d.now;
    let (hold, contactor) = (p.get("supply.holdup_ms") / 1000.0, p.get("stop.contactor_s"));
    let (mut runs, mut stood) = (vec![0.0f64; n], vec![None; n]);
    while d.now < t0 + 3.0 {
        if cut && d.now >= t0 + hold {
            d.live = false;
            d.brakes_lose_power();
        } else if !cut {
            // Control/runtime.py: SAFE_OFF takes the torque away and tells every moving axis to halt
            if d.now == t0 {
                (0..n).for_each(|i| {
                    d.halt(i);
                    d.power(i, false);
                });
            }
            d.live = d.now < t0 + contactor;
        }
        d.step(0.01);
        for i in 0..n {
            runs[i] = runs[i].max((d.s[i].at - at[i].0).abs());
            if d.s[i].speed == 0.0 && stood[i].is_none() {
                stood[i] = Some(d.now - t0);
            }
        }
    }
    let one = |(i, t): &(usize, Fastest)| {
        let x = &d.m.all[*i];
        let end = if t.to > t.from { t.limits[1] } else { t.limits[0] };
        let past = (x.mm(d.s[*i].at) - end) * (t.to - t.from).signum();
        Ran {
            axis: x.axis.clone(),
            turns: x.turns,
            up,
            runs: x.mm(runs[*i]).abs(),
            beyond: past.max(0.0),
            seconds: if at[*i].1.abs() > 0.1 { stood[*i].unwrap_or(9.0) } else { 0.0 },
            hangs: x.weight > 0.0,
        }
    };
    Event {
        axes: moves.iter().map(one).collect(),
        volts: d.u.iter().map(|u| (u.name.clone(), u.servo, u.most)).collect(),
        burnt: d.u.iter().map(|u| u.burnt).fold(0.0, f64::max),
    }
}

/// The power goes while every axis stands and holds its load: how far each load sinks before its brake grips, mm, and whether it still falls after two seconds.
pub fn drop(c: &Case) -> Vec<(String, f64, bool)> {
    let (mut d, p) = (c.drives(), &c.p);
    let n = d.s.len();
    (0..n).for_each(|i| d.power(i, true));
    (0..60).for_each(|_| d.step(0.01));
    let at: Vec<f64> = d.s.iter().map(|s| s.at).collect();
    let t0 = d.now;
    while d.now < t0 + 2.0 {
        if d.now >= t0 + p.get("supply.holdup_ms") / 1000.0 {
            d.live = false;
            d.brakes_lose_power();
        }
        d.step(0.01);
    }
    let sinks = |i: usize| {
        let (x, s) = (&d.m.all[i], &d.s[i]);
        (x.axis.clone(), x.mm(s.at - at[i]).abs(), s.speed != 0.0)
    };
    let mut out: Vec<_> = (0..n).filter(|i| d.m.all[*i].weight > 0.0).map(sinks).collect();
    out.sort_by(|a, b| b.1.total_cmp(&a.1));
    out
}
