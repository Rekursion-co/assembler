//! The recorded motion of a machine, as this build uses it: where every group stands at each step.

use std::collections::BTreeMap;

use serde_json::Value;

use crate::table::{Design, array, num, text};

pub type P3 = [f64; 3];

/// Turned by so many degrees round an axis through a point. The point counts from the origin of the machine.
#[derive(Clone, Copy, PartialEq, Debug)]
pub struct Turn {
    pub axis: usize,
    pub at: P3,
    pub deg: f64,
}

#[derive(Clone, Copy, PartialEq, Debug)]
pub struct Place {
    pub d: P3,
    pub turn: Option<Turn>,
}

pub type Move = BTreeMap<String, Place>;

/// Half of the way that the lift N01 has along the line in this room. The study had 4,850 mm between its two ends.
const N01: f64 = 240.0;
const N01_STUDY: f64 = 4850.0;

fn number(v: &Value) -> f64 {
    v.as_f64().unwrap_or_else(|| num(text(v)))
}

fn place(v: &Value) -> Place {
    let v = array(v);
    let n = |i: usize| v.get(i).map_or(0.0, number);
    let turn = (v.len() >= 8 && n(4).abs() > 1e-9).then(|| Turn {
        axis: crate::table::axis(text(&v[3])),
        deg: n(4),
        at: [n(5), n(6), n(7)],
    });
    Place { d: [n(0), n(1), n(2)], turn }
}

/// name of the job -> its moves, one after the other.
pub fn run(d: &Design, machine: &str) -> BTreeMap<String, Vec<Move>> {
    let j = d.json(&format!("study/motion/{machine}.json"));
    let moves = |t: &Value| -> Vec<Move> {
        let steps = array(t).iter().filter_map(|s| s["move"].as_object());
        steps.map(|m| m.iter().map(|(g, v)| (g.clone(), place(v))).collect()).collect()
    };
    let mut jobs: BTreeMap<String, Vec<Move>> =
        j["traces"].as_object().expect("traces").iter().map(|(k, t)| (k.clone(), moves(t))).collect();
    match machine {
        "N01" => shorten(&mut jobs),
        "N08" => jobs.values_mut().for_each(last_feeder),
        _ => {}
    }
    jobs
}

/// N01 runs over 520 mm in this room. After any stop the forks come in before the lift or the truck may move, then all goes home.
fn shorten(jobs: &mut BTreeMap<String, Vec<Move>>) {
    for p in jobs.values_mut().flatten().flat_map(|m| m.values_mut()) {
        let x = p.d[0];
        assert!(x.abs().min((x - N01_STUDY).abs()) < 100.0, "N01 stands at {x}, between its two ends");
        p.d[0] = if x.abs() < 100.0 { x - N01 } else { x - N01_STUDY + N01 };
    }
    let home = jobs["nominal"][0].clone();
    let rides = |m: &Move| (m["load"].d[2] - m["lift"].d[2]).abs() < 5.0;
    for t in jobs.values_mut() {
        let Some(last) = t.last().cloned() else { continue };
        let out = last["fork"].d[1];
        if out.abs() > 1.0 {
            let mut m = last.clone();
            m.get_mut("fork").unwrap().d[1] -= out;
            if (last["load"].d[1] - out - 575.0).abs() < 300.0 && rides(&last) {
                m.get_mut("load").unwrap().d[1] -= out;
            }
            t.push(m);
        }
        let last = t.last().unwrap().clone();
        let mut m: Move =
            last.iter().map(|(g, p)| (g.clone(), if g == "load" { *p } else { *home.get(g).unwrap_or(p) })).collect();
        if (last["load"].d[1] - 575.0).abs() < 1.0 && rides(&last) {
            for i in [0, 2] {
                let x = last["load"].d[i] - last["lift"].d[i] + m["lift"].d[i];
                m.get_mut("load").unwrap().d[i] = x;
            }
        }
        t.push(m);
    }
    let mut narrow = home.clone(); // the tray of 240 mm: both jaws reach 120 mm further in
    for (g, s) in [("jaw-1", 1.0), ("jaw1", -1.0)] {
        narrow.get_mut(g).unwrap().d[0] = home["cart"].d[0] + 120.0 * s;
    }
    jobs.insert("narrow tray".into(), vec![home.clone(), narrow, home]);
}

/// The study only picked from the first of the eight feeders of N08. The head also visits the last one.
fn last_feeder(t: &mut Vec<Move>) {
    let first = |m: &Move| m.get("head").is_some_and(|p| (p.d[0] - 152.0).abs() < 0.5) && m["z"].d[2].abs() < 0.5;
    let Some(i) = t.iter().position(first) else { return };
    let visit = [0.0, -36.0, 0.0].map(|dz| {
        let mut m = t[i].clone();
        for g in ["head", "z", "theta"] {
            let p = m.get_mut(g).unwrap();
            p.d[0] = 320.0;
            p.d[2] = if g == "head" { 0.0 } else { dz };
        }
        m
    });
    t.splice(i..i, visit);
}
