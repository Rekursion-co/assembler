//! N21 loads and tests every small board of a panel. This follows the wires of one test on paper: from the small computer over the load
//! card to the pad, and from the pad to the piece. Then it reads the test plan line by line.
//!
//! Reads the finished tables only. Shares nothing with electronics/tools_coil/stand.py, which writes them.

use std::collections::BTreeMap;

use crate::judge::{Finding, none};
use crate::models::sensor_board::{Board, ohm};
use crate::table::{Design, Row, num};

/// Ohm to 0 V of an input of the rail board R1, electronics/R1/README.md.
const INPUT: f64 = 94e3;
const CARD: &str = "../electronics/panel_card.csv";

/// Volts at input `k` of the stand. `kind`: resistor of the panel at pad 19.
fn volts(card: &[Row], k: &str, kind: Option<f64>) -> Option<f64> {
    let input = format!("IN{k}");
    let feeds = |pad: &str| match pad {
        "7" => Some(24.0),
        "12" => Some(5.0),
        _ => None,
    };
    let beside = |r: f64| r * INPUT / (r + INPUT);
    let to = card.iter().find(|r| r["to"] == input)?;
    if &to["through"] == "link" {
        // the resistor of the panel under one that goes up to a supply
        let up = card.iter().find(|r| r["to"] == to["pad"])?;
        let (u, down) = (ohm(&up["through"])?, kind.map_or(INPUT, beside));
        return Some(feeds(&up["pad"])? * down / (u + down));
    }
    let low = card.iter().find(|r| r["pad"] == input && &r["to"] == "0V")?;
    let (u, down) = (ohm(&to["through"])?, beside(ohm(&low["through"])?));
    Some(feeds(&to["pad"])? * down / (u + down))
}

/// Pad that a way of the three switches reaches. The loader counts pads from 20: way 0 of switch 1.
fn way(text: &str) -> Option<f64> {
    let (a, b) = text.strip_prefix("switch ")?.split_once(", way ")?;
    let (a, b) = (num(a), num(b));
    ((1.0..=3.0).contains(&a) && (0.0..16.0).contains(&b)).then_some(20.0 + 16.0 * (a - 1.0) + b)
}

/// One panel. `wanted`: program for work of every piece, by the lists of the design.
fn plan(d: &Design, board: &str, file: &str, wanted: &BTreeMap<String, String>, kind: Option<f64>) -> Vec<String> {
    let mut bad = vec![];
    let here = format!("../electronics/{board}");
    let (card, field) = (d.rows(CARD), d.rows(&format!("{here}/field.csv")));
    let (steps, loader) = (d.rows(&format!("{here}/{file}.csv")), d.json(&format!("{here}/loader.json")));
    for piece in wanted.keys() {
        let Some(pad) = loader["places"][piece].as_f64() else {
            bad.push(format!("no pad for piece {piece}"));
            continue;
        };
        let net = field.iter().find(|r| r.f("pad") == pad).map(|r| r["net"].replace('_', ""));
        if net != Some(format!("SWDIO{piece}")) {
            bad.push(format!("pad {pad} is not the data wire of piece {piece}"));
        }
        let joined: Vec<&Row> = card.iter().filter(|r| num(&r["to"]) == pad && way(&r["through"]).is_some()).collect();
        if joined.len() != 1 || way(&joined[0]["through"]) != Some(pad) {
            bad.push(format!("the card does not join pad {pad} with its way"));
        }
    }
    let power = |r: Option<&Row>, k: &str| r.is_some_and(|r| &r["kind"] == k && &r["what"] == "logic");
    if !power(steps.first(), "on") || !power(steps.last(), "off") {
        bad.push("the supply is not the first and the last step".into());
    }
    // per piece: the test program, at least three questions, the program for work
    let mut done: BTreeMap<&str, (bool, usize, bool)> = BTreeMap::new();
    for r in steps.iter() {
        let (what, piece) = r["what"].split_once('@').unwrap_or((&r["what"], ""));
        let (low, high) = (num(&r["low"]), num(&r["high"]));
        match &r["kind"] {
            "volts" => match volts(&card, what, kind) {
                // parts of 1 %, supplies of 2 %. A quarter away has to be noticed
                Some(v) if low < v * 0.96 && v * 1.04 < high && low > v * 0.75 && high < v * 1.25 => {}
                v => bad.push(format!("input {what} gets {v:.2?} V, {low} to {high} allowed")),
            },
            "load" | "ask" => {
                let Some(program) = wanted.get(piece) else {
                    bad.push(format!("{}: no such piece", &r["what"]));
                    continue;
                };
                let (tested, asked, works) = done.entry(piece).or_default();
                let known = loader["values"][what].is_array();
                match &r["kind"] {
                    "ask" if known && low <= high && (*tested || *works) => *asked += 1,
                    "load" if what.ends_with("test.bin") && !*tested => *tested = true,
                    "load" if what == program && *tested && *asked >= 3 && !*works => *works = true,
                    _ => bad.push(format!("{} is out of place", &r["what"])),
                }
            }
            _ => {}
        }
    }
    let left = wanted.keys().filter(|p| !done.get(p.as_str()).is_some_and(|q| q.2)).count();
    if left > 0 {
        bad.push(format!("{left} pieces leave without their program"));
    }
    bad
}

/// The loader waits until a program says that it runs. One that never does is refused.
fn speaks(d: &Design, board: &str, program: &str) -> bool {
    let chip = if board == "T1" || board == "G1" { board } else { "coil" };
    let read = |file: &str| {
        let p = format!("../electronics/{chip}/chip/src/{file}");
        if d.path(&p).exists() { d.text(&p) } else { String::new() }
    };
    let own = read(&format!("bin/{}.rs", program.trim_end_matches(".bin")));
    !own.is_empty()
        && [own, read("lib.rs")].iter().any(|t| t.contains("put(0, 1)") || t.contains("put(stand::READY, 1)"))
}

pub fn finding(d: &Design) -> Finding {
    let mut bad = vec![];
    let (mut plans, mut pieces) = (0, 0);
    let mut see = |board: &'static str, file: String, wanted: BTreeMap<String, String>, kind: Option<f64>| {
        plans += 1;
        pieces += wanted.len();
        bad.extend(plan(d, board, &file, &wanted, kind).into_iter().map(|b| format!("{board} {file}: {b}")));
        let mut programs: Vec<&String> = wanted.values().collect();
        programs.sort();
        programs.dedup();
        for p in programs.into_iter().filter(|p| !speaks(d, board, p)) {
            bad.push(format!("{board}: {p} never says that it runs"));
        }
    };
    // lists with a column for the panel: file, name of the piece, plan when all panels are alike or one for each
    for (board, list, piece) in [("T1", "programs", "sensor"), ("G1", "programs", "sensor"), ("F1", "cap", "piece")] {
        let rows = d.rows(&format!("../electronics/{board}/{list}.csv"));
        let mut panels: BTreeMap<String, BTreeMap<String, String>> = BTreeMap::new();
        for r in rows.iter() {
            panels.entry(r["panel"].into()).or_default().insert(r[piece].into(), r["program"].into());
        }
        let kind = (board != "F1").then(|| Board { d, area: "finisher", folder: board }.resistor("R0"));
        for (name, wanted) in panels {
            let one = d.path(&format!("../electronics/{board}/tests.csv")).exists();
            see(board, if one { "tests".into() } else { format!("tests_{name}") }, wanted, kind);
        }
    }
    let places = d.rows("../electronics/I1/places.csv");
    see("I1", "tests".into(), places.iter().map(|r| (r["piece"].into(), "i1.bin".into())).collect(), None);
    none("finisher.panels", "Mistakes between test plans, load card, pads and programs of the sensor panels", "faults", &bad, 4)
        .basis(format!(
            "{plans} panels with {pieces} pieces: panel_card.csv, field.csv, loader.json, tests*.csv, programs.csv, cap.csv, places.csv. 94 kOhm at each input of the stand"
        ))
        .note("Whether a program says that it runs is only read in its text. No chip has run one")
}
