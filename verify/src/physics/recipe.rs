//! The soldering recipe in the simulated oven, without the control program.
//!
//! The heater control of Control/runtime.py is copied here, so that thousands of ovens with other unknown values can be
//! tried in seconds. The scene `oven` runs the real program against the same oven and compares both.

use super::heat::{Orders, Oven, Solder};
use super::values::{Dice, Values};
use crate::table::{Design, Row};

const DT: f64 = 0.1; // s

/// What a SAC305 no-clean paste accepts at the solder joint: name, lowest, highest. Data sheet of Indium5.1ATR,
/// form 98521 R2, column "acceptable". Only the highest peak is lower than there (262 °C), to spare the parts.
pub const WINDOW: [(&str, f64, f64); 6] = [
    ("peak", 230.0, 250.0),             // °C
    ("time above 217 °C", 30.0, 100.0), // s
    ("soak", 0.0, 120.0),               // s from 140 to 170 °C, may be left out
    ("average heating", 0.5, 2.5),      // K/s from the room to the peak
    ("steepest heating", 0.0, 3.0),     // K/s
    ("cooling", 0.5, 6.0),              // K/s
];

fn figures(s: &Solder) -> [f64; 6] {
    [s.peak, s.liquid, s.soak, s.ramp, s.rise, s.fall]
}

/// The heater as the lists have it.
#[derive(Clone, Copy, Debug)]
pub struct Heater {
    pub watts: f64, // that arrive: the cable takes its share
    pub limit: f64, // °C where the limit relay opens
}

impl Heater {
    pub fn read(d: &Design) -> Heater {
        let list = d.rows("Electrical/heaters.csv");
        let h = list.iter().find(|h| &h["machine"] == "N09").expect("oven in heaters.csv");
        let feeds = d.rows("Electrical/feeds.csv");
        let f = feeds.iter().find(|f| f["feed"].starts_with("N09 Oven")).expect("feed of the oven");
        let ohm = 2.0 * 0.0225 * f.f("length_m") / f.f("cable_mm2"); // warm copper
        let own = h.f("volts") / h.f("heater_A");
        Heater { watts: h.f("watts") * (own / (own + ohm)).powi(2), limit: h.f("limit_C") }
    }
}

#[derive(Clone, Debug)]
pub enum Order {
    Heat { to: f64, rate: f64, hold: f64, most: f64 }, // °C of the air, K/s, s, s until it is a fault
    Cool { to: f64, most: f64 },
    Wait(f64),
}

#[derive(Clone, Debug)]
pub struct Recipe(pub Vec<Order>);

impl Recipe {
    pub fn read(d: &Design) -> Recipe {
        let one = |r: &Row| match &r["do"] {
            "heat" => {
                Some(Order::Heat { to: r.f("value"), rate: r.f("rate_K_s"), hold: r.f("hold_s"), most: r.f("most_s") })
            }
            "cool" => Some(Order::Cool { to: r.f("value"), most: r.f("most_s") }),
            "wait" => Some(Order::Wait(r.f("value"))),
            _ => None,
        };
        Recipe(d.rows("inputs/recipes.csv").iter().filter(|r| &r["machine"] == "N09").filter_map(one).collect())
    }
}

pub struct Run {
    pub why: String, // empty: the list went through
    pub oven: Oven,
    pub after: Vec<f64>, // °C of the hottest place of the board after each wait: then the door opens or the tray moves
}

/// Out of the window: the names of the figures, for one place of the board.
pub fn off(s: &Solder) -> Vec<&'static str> {
    WINDOW.iter().zip(figures(s)).filter(|((_, a, b), v)| v < a || v > b).map(|(w, _)| w.0).collect()
}

impl Run {
    pub fn faults(&self) -> Vec<String> {
        let mut out: Vec<String> = (["hottest", "coldest"].iter().zip(&self.oven.solder))
            .flat_map(|(place, s)| off(s).into_iter().map(move |n| format!("{n} at the {place} place")))
            .collect();
        if !self.why.is_empty() {
            out.push(format!("the program stops: {}", self.why));
        }
        out
    }

    pub fn good(&self) -> bool {
        self.why.is_empty() && self.oven.solder.iter().all(|s| off(s).is_empty())
    }

    pub fn words(&self) -> String {
        let [hot, cold] = &self.oven.solder;
        format!(
            "peak {:.0} to {:.0} °C, {:.0} to {:.0} s above 217 °C, {:.0} s from 140 to 170 °C, heating {:.2} K/s on average, cooling {:.2} K/s",
            cold.peak,
            hot.peak,
            cold.liquid.min(hot.liquid),
            hot.liquid.max(cold.liquid),
            hot.soak.max(cold.soak),
            cold.ramp.min(hot.ramp),
            cold.fall.min(hot.fall)
        )
    }
}

/// Plays a recipe from a cold oven.
pub fn play(p: &Values, h: Heater, r: &Recipe) -> Run {
    play_in(Oven::new(p, h.watts, h.limit), r)
}

pub fn play_in(mut o: Oven, r: &Recipe) -> Run {
    let mut c = Control::new(&o);
    let (mut why, mut after) = (String::new(), vec![]);
    let heating = Orders { heater: false, fan: true, cooling: false, power: true };
    let cooling = Orders { cooling: true, ..heating };
    for x in &r.0 {
        let begin = o.t;
        match *x {
            Order::Heat { to, rate, hold, most } => {
                let mut reached = None;
                while why.is_empty() && reached.is_none_or(|t| o.t - t < hold) {
                    why = c.look(&o, to, rate);
                    o.step(DT, Orders { heater: c.on, ..heating });
                    if reached.is_none() && mean(&o) >= to - NEAR {
                        reached = Some(o.t);
                    }
                    if o.t - begin > most {
                        why = "takes too long".into();
                    }
                }
            }
            Order::Cool { to, most } => {
                while why.is_empty() && o.shows(1).max(o.shows(2)) > to {
                    o.step(DT, cooling);
                    if o.t - begin > most {
                        why = "takes too long to cool".into();
                    }
                }
            }
            Order::Wait(s) => {
                while o.t < begin + s {
                    o.step(DT, cooling);
                }
                after.push(o.board[0].max(o.board[1]));
            }
        }
        if !why.is_empty() {
            break;
        }
    }
    Run { why, oven: o, after }
}

fn mean(o: &Oven) -> f64 {
    (o.shows(1) + o.shows(2)) / 2.0
}

// The values of Control/runtime.py. The scene `oven` notices when they no longer agree
const NEAR: f64 = 3.0; // K
const APART: f64 = 25.0; // K, two sensors of one heater
const OVER: f64 = 15.0; // K above the set value
const LEAD: f64 = 15.0; // K the set value runs ahead
const GAIN: f64 = 0.08; // share of power for each K
const SETTLE: f64 = 120.0; // s
const PERIOD: f64 = 2.0; // s
const NO_HEAT: f64 = 60.0; // s

/// The heater control: a ramp, a controller with a memory, and a relay that is on for a part of every two seconds.
struct Control {
    ramp: f64,
    memory: f64,
    slow: f64,
    low: f64,
    on: bool,
}

impl Control {
    fn new(o: &Oven) -> Control {
        Control { ramp: mean(o), memory: 0.0, slow: o.t, low: mean(o), on: false }
    }

    /// Returns the fault, or an empty text.
    fn look(&mut self, o: &Oven, to: f64, rate: f64) -> String {
        let (a, b, t) = (o.shows(1), o.shows(2), mean(o));
        if a.min(b) <= -20.0 || a.max(b) >= o.limit - 5.0 {
            return "a sensor is broken or the oven is too hot".into();
        } else if (a - b).abs() > APART {
            return "the two sensors differ".into();
        } else if t > self.ramp.max(to) + OVER {
            return "hotter than asked".into();
        }
        if self.ramp < to {
            self.ramp = to.min(self.ramp + rate * DT).min(t + LEAD);
        }
        let e = self.ramp - t;
        let u = GAIN * e + self.memory;
        if 0.0 < u && u < 1.0 {
            self.memory += GAIN / SETTLE * e * DT;
        }
        self.memory = self.memory.clamp(0.0, 1.0);
        if u < 0.95 || t > self.low + 3.0 {
            (self.slow, self.low) = (o.t, t);
        } else if o.t - self.slow > NO_HEAT {
            return "full power and it does not get warmer".into();
        }
        self.on = o.t % PERIOD < u * PERIOD;
        String::new()
    }
}

/// Of so many ovens, each with other unknown values: the share in which the paste melts as it should, and how often each figure is out.
pub fn sure(p: &Values, h: Heater, r: &Recipe, n: usize) -> (f64, Vec<(String, usize)>) {
    let mut dice = Dice::new(9);
    let draws: Vec<Values> = (0..n).map(|_| p.draw(&mut dice, None)).collect();
    let cores = std::thread::available_parallelism().map_or(2, |c| c.get().div_ceil(2));
    let runs: Vec<(bool, Vec<String>)> = std::thread::scope(|s| {
        let part = |c: &[Values]| {
            let one = |p: &Values| {
                let run = play(p, h, r);
                (run.good(), run.faults())
            };
            c.iter().map(one).collect::<Vec<_>>()
        };
        let running: Vec<_> = draws.chunks(n.div_ceil(cores)).map(|c| s.spawn(move || part(c))).collect();
        running.into_iter().flat_map(|t| t.join().unwrap()).collect()
    });
    let mut why: std::collections::BTreeMap<String, usize> = Default::default();
    runs.iter().flat_map(|r| &r.1).for_each(|w| *why.entry(w.clone()).or_default() += 1);
    let mut why: Vec<_> = why.into_iter().collect();
    why.sort_by_key(|w| std::cmp::Reverse(w.1));
    (runs.iter().filter(|r| r.0).count() as f64 / n as f64, why)
}

/// How far a run is out of the window, or how near its inside edges: smaller is better, below zero all figures are inside.
fn far(run: &Run) -> f64 {
    let stopped = if run.why.is_empty() { 0.0 } else { 3.0 + (250.0 - run.oven.solder[1].peak).max(0.0) / 50.0 };
    let one = |s: &Solder| {
        let edge = |((_, a, b), v): (&(&str, f64, f64), f64)| {
            let out = if *a == 0.0 { v - b } else { (a - v).max(v - b) };
            out / (b - a)
        };
        WINDOW.iter().zip(figures(s)).map(edge).fold(f64::MIN, f64::max)
    };
    one(&run.oven.solder[0]).max(one(&run.oven.solder[1])) + stopped
}

const LOWEST: [f64; 9] = [140.0, 0.3, 0.0, 160.0, 0.2, 0.0, 235.0, 0.3, 0.0];
const HIGHEST: [f64; 9] = [210.0, 2.5, 200.0, 240.0, 2.5, 120.0, 272.0, 2.5, 150.0];
const STEP: [f64; 9] = [8.0, 0.3, 20.0, 8.0, 0.3, 15.0, 4.0, 0.3, 12.0];

/// Three heating steps as nine numbers, and what follows them.
fn build(v: &[f64], after: &Recipe) -> Recipe {
    let heat = |x: &[f64]| Order::Heat { to: x[0], rate: x[1], hold: x[2], most: 600.0 };
    let rest = after.0.iter().filter(|x| !matches!(x, Order::Heat { .. })).cloned();
    Recipe(v.chunks(3).map(heat).chain(rest).collect())
}

/// Changes the numbers at random and keeps what is better, until the score is as low as `enough`.
fn climb(first: &[f64], tries: usize, seed: u64, enough: f64, score: impl Fn(&[f64]) -> f64) -> (f64, Vec<f64>) {
    let mut dice = Dice::new(seed);
    let mut best = (score(first), first.to_vec());
    for n in 0..tries {
        if best.0 <= enough {
            break;
        }
        let mut v = best.1.clone();
        for i in 0..v.len() {
            if n < tries / 8 {
                v[i] = LOWEST[i] + (HIGHEST[i] - LOWEST[i]) * dice.roll(); // anywhere
            } else if dice.roll() < 0.4 {
                let wide = if dice.roll() < 0.5 { 1.5 } else { 0.4 };
                v[i] = (v[i] + STEP[i] * (dice.roll() + dice.roll() - 1.0) * wide).clamp(LOWEST[i], HIGHEST[i]);
            }
        }
        let s = score(&v);
        if s < best.0 {
            best = (s, v);
        }
    }
    best
}

fn numbers(r: &Recipe) -> Vec<f64> {
    let of = |x: &Order| match x {
        Order::Heat { to, rate, hold, .. } => vec![*to, *rate, *hold],
        _ => vec![],
    };
    r.0.iter().flat_map(of).collect()
}

/// Looks for a recipe that stays inside the window in the likely oven, and then in as many other ovens as possible.
/// With the values that trial P02 measures it finds the recipe for the real oven.
pub fn search(p: &Values, h: Heater, start: &Recipe, tries: usize) -> (Recipe, f64) {
    let mut dice = Dice::new(5);
    let draws: Vec<Values> = (0..48).map(|_| p.draw(&mut dice, None)).collect();
    let score = |v: &[f64]| {
        let r = build(v, start);
        let likely = far(&play(p, h, &r));
        if likely > -0.02 {
            return 100.0 + likely;
        }
        draws.iter().map(|q| far(&play(q, h, &r)).clamp(0.0, 1.0)).sum()
    };
    let first = numbers(start);
    let climbs: Vec<(f64, Vec<f64>)> = std::thread::scope(|s| {
        let (first, score) = (&first, &score);
        let running: Vec<_> = (0..8).map(|k| s.spawn(move || climb(first, tries, 100 + k, 0.0, score))).collect();
        running.into_iter().map(|t| t.join().unwrap()).collect()
    });
    let best = climbs.into_iter().min_by(|a, b| a.0.total_cmp(&b.0)).unwrap();
    (build(&best.1, start), best.0)
}

/// The share of all possible ovens for which some good recipe exists: is the hardware strong enough?
pub fn able(p: &Values, h: Heater, start: &Recipe, n: usize) -> f64 {
    let mut dice = Dice::new(11);
    let draws: Vec<Values> = (0..n).map(|_| p.draw(&mut dice, None)).collect();
    let first = numbers(start);
    let one = |q: &Values| {
        let score = |v: &[f64]| far(&play(q, h, &build(v, start)));
        (0..3).any(|k| climb(&first, 250, 7 + k, 0.0, score).0 <= 0.0)
    };
    let good: usize = std::thread::scope(|s| {
        let running: Vec<_> =
            (draws.chunks(n.div_ceil(8))).map(|c| s.spawn(|| c.iter().filter(|q| one(q)).count())).collect();
        running.into_iter().map(|t| t.join().unwrap()).sum()
    });
    good as f64 / n as f64
}
