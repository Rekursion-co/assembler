//! The bar that locks the four hatches of the gauge cell: do its hooks hold every hatch while the key is in the lock, does
//! every hatch open when the key is out, and what happens when somebody pulls hard?

use super::gauging::p;
use super::motorcell::{Cell, Part};
use crate::judge::{Finding, Worst, least, none, round};
use crate::table::Design;

const SHEAR: f64 = 0.6 * 800.0; // N/mm², screws of class 8.8 across their thread
const YIELD: (f64, f64) = (275.0, 250.0); // N/mm², S275 up to 16 mm and EN AW-6082 T6

/// A part and its numbered sisters: "Hatch" and "Hatch 2", not "Hatch rail".
fn named<'a>(c: &'a Cell, name: &str) -> Vec<&'a Part> {
    let mine = |n: &str| n.strip_prefix(name).is_some_and(|rest| rest.is_empty() || rest.trim().parse::<u32>().is_ok());
    c.parts.iter().filter(|q| mine(&q.name)).collect()
}

fn steps(from: f64, to: f64, by: f64) -> impl Iterator<Item = f64> {
    (0..((to - from) / by).max(0.0) as usize).map(move |i| from + (i as f64 + 0.5) * by)
}

/// How far the bar can go to the right until the ends of its slots meet the pins.
fn slide(bar: &Part, pins: &[&Part]) -> f64 {
    let y = (bar.lo[1] + bar.hi[1]) / 2.0;
    let free = |by: f64| {
        pins.iter().all(|q| {
            let (x, z) = ((q.lo[0] + q.hi[0]) / 2.0, (q.lo[2] + q.hi[2]) / 2.0);
            (0..24).all(|i| {
                let (s, c) = (f64::from(i) * 15.0_f64.to_radians()).sin_cos();
                !bar.solid([x + 4.0 * c - by, y, z + 4.0 * s])
            })
        })
    };
    if !free(0.0) {
        return 0.0;
    }
    (1..200).map(|i| f64::from(i) * 0.5).take_while(|by| free(*by)).last().unwrap_or(0.0)
}

/// Area in mm² in which the bar, moved to the right, stands in front of a rail, left and right of the middle.
fn covered(bar: &Part, rail: &Part, by: f64) -> [f64; 2] {
    let y = (bar.lo[1] + bar.hi[1]) / 2.0;
    let middle = (rail.lo[0] + rail.hi[0]) / 2.0;
    let mut area = [0.0; 2];
    for x in steps(rail.lo[0], rail.hi[0], 1.0) {
        for z in steps(rail.lo[2], bar.hi[2], 1.0) {
            let behind = || steps(bar.hi[1], rail.hi[1], 0.5).any(|v| rail.solid([x, v, z]));
            if bar.solid([x - by, y, z]) && behind() {
                area[usize::from(x > middle)] += 1.0;
            }
        }
    }
    area
}

/// The arm stands on the bar and carries the key. A push along the bar bends it and turns it on its screws.
fn key_arm(d: &Design, arm: Option<&Part>, key: &Part, push: f64) -> [(&'static str, f64); 2] {
    let names = ["the arm of the key", "the screws of the key arm"];
    let screws = d.rows("Gauge/data/screws.csv");
    let mine: Vec<_> = screws.iter().filter(|s| s["parts"].split(" + ").any(|q| q == "Key arm")).collect();
    let mine: Vec<_> = mine.iter().filter(|s| s["parts"].contains("Lock bar")).collect();
    let (Some(arm), false) = (arm, mine.is_empty()) else { return [(names[0], 0.0), (names[1], 0.0)] };
    let n = mine.len() as f64;
    let mid = |k: &str| mine.iter().map(|s| s.f(k)).sum::<f64>() / n;
    let (x0, z0) = (mid("x"), mid("z"));
    let turn = push * ((key.lo[2] + key.hi[2]) / 2.0 - z0);
    // the arm has a wide cover at its upper end, so every height between the screws and the key has a section of its own
    let (thick, ymid) = (arm.hi[1] - arm.lo[1], (arm.lo[1] + arm.hi[1]) / 2.0);
    let zkey = (key.lo[2] + key.hi[2]) / 2.0;
    let bent = steps(z0.min(zkey), z0.max(zkey), 1.0)
        .map(|z| {
            let full: Vec<f64> =
                steps(arm.lo[0], arm.hi[0], 0.25).map(|x| x + 0.125).filter(|x| arm.solid([*x, ymid, z])).collect();
            let xm = full.iter().sum::<f64>() / full.len() as f64;
            let inertia: f64 = full.iter().map(|x| (x - xm).powi(2) * 0.25 * thick).sum();
            let edge = full.iter().map(|x| (x - xm).abs()).fold(0.0, f64::max) + 0.125;
            if full.is_empty() { f64::INFINITY } else { push * (zkey - z).abs() * edge / inertia }
        })
        .fold(0.0, f64::max);
    let polar: f64 = mine.iter().map(|s| (s.f("x") - x0).powi(2) + (s.f("z") - z0).powi(2)).sum();
    let hardest = (mine.iter())
        .map(|s| {
            let area = match &s["size"] {
                "M3" => 5.03,
                "M4" => 8.78,
                "M5" => 14.2,
                _ => f64::NAN,
            };
            let along = push / n + turn * (s.f("z") - z0).abs() / polar;
            along.hypot(turn * (s.f("x") - x0) / polar) / area
        })
        .fold(0.0, f64::max);
    [(names[0], YIELD.0 / bent), (names[1], SHEAR / hardest)]
}

const HOOKS: &str = "Hatches of the gauge cell that the bar does not hold or does not let go";

pub fn run(c: &Cell, d: &Design, show: usize) -> Vec<Finding> {
    let one = |n: &str| named(c, n).first().copied();
    let (rails, pins) = (named(c, "Hatch rail"), named(c, "Lock bar pin"));
    let (Some(bar), Some(key), Some(lock)) = (one("Lock bar"), one("Lock key"), one("Lock")) else {
        let lost = vec!["the bar, the key or the lock is missing".to_string()];
        return vec![none("gauging.hooks", HOOKS, "faults", &lost, show)];
    };
    let mut bad = vec![];
    let way = slide(bar, &pins);
    let mut low = Worst::least();
    let doors = named(c, "Hatch");
    if rails.len() != doors.len() || rails.is_empty() {
        bad.push(format!("{} hatches and {} rails", doors.len(), rails.len()));
    }
    let boards = named(c, "Bridge board");
    let springs = named(c, "Spring contact");
    for r in &rails {
        let (shut, open) = (covered(bar, r, 0.0), covered(bar, r, way));
        if shut.iter().any(|a| *a < 150.0) {
            bad.push(format!("{}: the hooks cover only {:.0} and {:.0} mm² when locked", r.name, shut[0], shut[1]));
        }
        if open.iter().any(|a| *a > 0.0) {
            bad.push(format!("{}: a hook is still in the way after {way:.1} mm", r.name));
        }
        let here = |q: &&&Part| q.lo[0] > r.lo[0] && q.hi[0] < r.hi[0];
        let touch = |s: &&&Part| {
            let at = [(s.lo[0] + s.hi[0]) / 2.0, 0.0, (s.lo[2] + s.hi[2]) / 2.0];
            boards.iter().any(|b| {
                (s.lo[1] - b.hi[1]).abs() < 0.3
                    && [0, 2].iter().all(|i| at[*i] > b.lo[*i] + 0.8 && at[*i] < b.hi[*i] - 0.8)
            })
        };
        let n = springs.iter().filter(here).filter(touch).count();
        if n != 6 {
            bad.push(format!("{}: {n} of 6 springs touch the board of the hatch", r.name));
        }
    }
    // the key goes 27.4 mm into the head of the lock
    let z = (key.lo[2] + key.hi[2]) / 2.0;
    let y = (key.lo[1] + key.hi[1]) / 2.0;
    let face = steps(lock.lo[0], lock.hi[0], 0.1).filter(|x| lock.solid([*x, y - 7.0, z])).last().unwrap_or(f64::NAN);
    let (inside, left) = (face - key.lo[0], face - key.lo[0] - way);
    if !(26.0..28.5).contains(&inside) {
        bad.push(format!("the key is {inside:.1} mm in the lock and not 27"));
    }
    if left > 0.0 || left.is_nan() {
        bad.push(format!("the key is still {left:.1} mm in the lock when the bar is open"));
    }
    let count = none("gauging.hooks", HOOKS, "faults", &bad, show)
        .basis("the bar moved to both ends of its slots, bodies as drawn");

    // a person pulls at the middle of a rail with both hands. The webs of the frame carry the bar beside every hatch
    let pull = p(d, "hatch_pull_N");
    let around = d.rows("Gauge/data/around.csv");
    let webs: Vec<(f64, f64)> = around
        .iter()
        .filter(|r| (0.0..12.0).contains(&(bar.hi[1] - r.f("y1"))) && r.f("z0") < bar.hi[2] && r.f("z1") > bar.hi[2])
        .map(|r| (r.f("x0"), r.f("x1")))
        .collect();
    let ymid = (bar.lo[1] + bar.hi[1]) / 2.0;
    let t = bar.hi[1] - bar.lo[1];
    for r in &rails {
        let m = (r.lo[0] + r.hi[0]) / 2.0;
        let left = webs.iter().map(|w| w.1).filter(|x| *x < m).fold(f64::NEG_INFINITY, f64::max);
        let right = webs.iter().map(|w| w.0).filter(|x| *x > m).fold(f64::INFINITY, f64::min);
        if !left.is_finite() || !right.is_finite() {
            low.see(0.0, format!("no web of the frame beside {}", r.name));
            continue;
        }
        // height of the bar in the opening, and its hooks
        let tall = |x: f64| steps(bar.lo[2], bar.hi[2], 0.5).filter(|z| bar.solid([x, ymid, *z])).count() as f64 * 0.5;
        let body = steps(left, right, 1.0).map(tall).fold(f64::INFINITY, f64::min);
        let hooks: Vec<f64> = steps(left, right, 1.0).filter(|x| tall(*x) > body + 5.0).collect();
        let (Some(a), Some(b)) = (hooks.first(), hooks.last()) else {
            low.see(0.0, format!("{} has no hooks", r.name));
            continue;
        };
        let hook = hooks.len() as f64 / 2.0; // width of one
        let reach = steps(*a, a + 1.0, 1.0).map(tall).fold(0.0, f64::max) - body;
        let to_web = (a + hook / 2.0 - left).max(right - b + hook / 2.0);
        // bending between the webs, and the twist of a hook that stands above the bar
        let bend = pull / 2.0 * to_web / (body * t * t / 6.0);
        let twist = pull / 2.0 * (body + reach) / 2.0 / (0.267 * body * t * t);
        low.see(YIELD.0 / (bend * bend + 3.0 * twist * twist).sqrt(), format!("{}, the bar", r.name));
        low.see(YIELD.0 / (pull / 2.0 * reach / 2.0 / (hook * t * t / 6.0)), format!("{}, a hook", r.name));
        // the lip of the rail behind a hook, clamped where the rail gets thick
        let x = a + hook / 2.0;
        let deep = |z: f64| steps(r.lo[1], r.hi[1], 0.25).filter(|v| r.solid([x, *v, z])).count() as f64 * 0.25;
        let lip = deep(r.lo[2] + 1.0);
        let thick = steps(r.lo[2], r.hi[2], 0.5).find(|z| deep(*z) > lip + 3.0).unwrap_or(r.hi[2]);
        let arm = thick - (bar.lo[2] + body + reach / 2.0);
        let wide = hook + 2.0 * arm;
        low.see(YIELD.1 / (pull / 2.0 * arm / (wide * lip * lip / 6.0)), format!("{}, its lip", r.name));
        // the rail between its hooks. Only the solid strip below the groove counts
        let y_in = (r.lo[1] + r.hi[1]) / 2.0;
        let strip = steps(thick, r.hi[2], 0.5).take_while(|z| r.solid([m, y_in, *z])).count() as f64 * 0.5;
        let deep = r.hi[1] - r.lo[1] - 3.0;
        low.see(YIELD.1 / (pull * (b - a) / 4.0 / (strip * deep * deep / 6.0)), format!("{}, the rail", r.name));
    }
    let push = p(d, "bar_push_N");
    low.see(1500.0 / push, "the lock, when somebody pushes the bar");
    for (name, v) in key_arm(d, one("Key arm"), key, push) {
        low.see(v, name);
    }
    let strong = least(
        "gauging.pull",
        "Strength of the locked bar, its hooks and the rails over a hard pull on a hatch",
        low.value().map(|v| round(v, 2)),
        "x",
        1.5,
    )
    .worst(low.at)
    .basis("beams between the webs of the frame, yield of S275 and EN AW-6082, 1500 N from the data sheet of the lock")
    .note("The pull of 1,000 N and the push of 500 N are assumptions");
    vec![count, strong]
}
