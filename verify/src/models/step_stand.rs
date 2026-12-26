//! The test stand of N21 with the board D4 in it: the resistors of the load card and of the board become one net of conductors, and
//! Kirchhoff's law says what the inputs of the stand must see. Takes the nets from the drawing of the board and the resistors from the
//! load card, and knows nothing of the program that wrote the limits of the steps.

use std::collections::BTreeMap;

use crate::judge::{Finding, most, none};
use crate::table::{Design, found, num};

const HERE: &str = "../electronics/D4";
/// An input of the stand: 94 kOhm to 0 V, and nothing above 5 V has a meaning (tests of the stand: inputs of the board R1).
const LOAD: f64 = 94e3;
const TOP: f64 = 5.0;

/// Something that is wrong with the board.
#[derive(Clone, Default)]
struct Harm {
    /// A supply of the board and the factor on its voltage.
    rail: Option<(&'static str, f64)>,
    /// A part that is not there.
    gone: Option<String>,
    /// Two nets that touch.
    joined: Option<(&'static str, &'static str)>,
}

#[derive(Clone, Copy)]
struct State {
    logic: bool,
    motor: bool,
    clamp: bool,
}

struct Net {
    names: BTreeMap<String, usize>,
    links: Vec<(usize, usize, f64)>,
    fixed: BTreeMap<usize, f64>,
}

impl Net {
    fn node(&mut self, name: &str) -> usize {
        let n = self.names.len();
        *self.names.entry(name.to_string()).or_insert(n)
    }
    fn link(&mut self, a: &str, b: &str, ohm: f64) {
        let (a, b) = (self.node(a), self.node(b));
        self.links.push((a, b, 1.0 / ohm));
    }
    fn hold(&mut self, name: &str, volts: f64) {
        let n = self.node(name);
        self.fixed.insert(n, volts);
    }
    /// Voltages of all nodes: Gauss with the largest pivot. A trace of 1 GOhm to 0 V holds what hangs on nothing.
    fn solve(&self) -> Vec<f64> {
        let n = self.names.len();
        let mut m = vec![vec![0.0; n + 1]; n];
        for (i, row) in m.iter_mut().enumerate() {
            row[i] = 1e-9;
        }
        for &(a, b, g) in &self.links {
            m[a][a] += g;
            m[b][b] += g;
            m[a][b] -= g;
            m[b][a] -= g;
        }
        for (&i, &v) in &self.fixed {
            m[i] = vec![0.0; n + 1];
            m[i][i] = 1.0;
            m[i][n] = v;
        }
        for c in 0..n {
            let p = (c..n).max_by(|a, b| m[*a][c].abs().total_cmp(&m[*b][c].abs())).unwrap();
            m.swap(c, p);
            let top = m[c].clone();
            for row in m.iter_mut().skip(c + 1) {
                let f = row[c] / top[c];
                if f != 0.0 {
                    for (x, t) in row.iter_mut().zip(&top).skip(c) {
                        *x -= f * t;
                    }
                }
            }
        }
        let mut v = vec![0.0; n];
        for c in (0..n).rev() {
            let s: f64 = (c + 1..n).map(|k| m[c][k] * v[k]).sum();
            v[c] = (m[c][n] - s) / m[c][c];
        }
        v
    }
}

/// "33 kOhm 1 %" in ohm. None: no resistor.
fn ohm(text: &str) -> Option<f64> {
    if text == "link" {
        return Some(1e-3);
    }
    let v = num(&found(r"^([\d.]+) k?Ohm", text)?);
    Some(if text.contains("kOhm") { 1e3 * v } else { v })
}

/// The voltages at the inputs IN1 to IN7.
fn inputs(d: &Design, state: State, harm: &Harm) -> BTreeMap<String, f64> {
    let mut net = Net { names: BTreeMap::new(), links: vec![], fixed: BTreeMap::new() };
    let mut pads: BTreeMap<String, String> = BTreeMap::new(); // test pad -> net
    let mut parts: BTreeMap<String, BTreeMap<String, String>> = BTreeMap::new();
    for r in d.rows(&format!("{HERE}/made/netlist.csv")).iter() {
        if let Some(n) = r["part"].strip_prefix("TP") {
            pads.insert(n.into(), r["net"].into());
        }
        parts.entry(r["part"].into()).or_default().insert(r["pin"].into(), r["net"].into());
    }
    for p in d.rows(&format!("{HERE}/made/place.csv")).iter() {
        if harm.gone.as_deref() == Some(&p["part"]) {
            continue;
        }
        let pins = &parts[&p["part"]];
        let between: Vec<(&str, &str, f64)> = match &p["kind"] {
            "R33" => vec![("1", "2", 33.0)],
            "R50" => vec![("1", "2", 49.9)],
            "R1K" => vec![("1", "2", 1e3)],
            "R5K1" => vec![("1", "2", 5.1e3)],
            "R10K" => vec![("1", "2", 1e4)],
            "R100K" => vec![("1", "2", 1e5)],
            "SHUNT" => vec![("1", "2", 0.05)],
            "FUSE" | "PTC" | "BEAD" => vec![("1", "2", 0.2)],
            "LAN" => vec![("5", "3", 0.4), ("3", "4", 0.4), ("1", "6", 0.4), ("6", "2", 0.4)], // windings with their middle
            _ => vec![],
        };
        for (a, b, r) in between {
            if let (Some(a), Some(b)) = (pins.get(a), pins.get(b)) {
                net.link(a, b, r);
            }
        }
    }
    let name = |n: &str| match n {
        "0V" => "GND".to_string(),
        n if n.parse::<u8>().is_ok() => pads.get(n).unwrap_or_else(|| panic!("test pad {n} is empty")).clone(),
        n => format!("card {n}"),
    };
    for r in d.rows(&format!("{HERE}/load_card.csv")).iter() {
        if let Some(o) = ohm(&r["through"]) {
            net.link(&name(&r["pad"]), &name(&r["to"]), o);
        }
    }
    let share = |n: &str| harm.rail.filter(|h| h.0 == n).map_or(1.0, |h| h.1);
    net.hold("GND", 0.0);
    if state.logic {
        net.hold("card logic", 24.0);
        for (n, v) in [("5V", 5.0), ("3V3", 3.3), ("12V", 12.6)] {
            net.hold(n, v * share(n));
        }
    }
    net.hold("card 48V", 48.0);
    if state.motor {
        net.link("card 48V", "card FEED", 0.2);
    }
    if state.clamp {
        net.link("CLAMP", "GND", 0.05);
    }
    if let Some((a, b)) = harm.joined {
        net.link(a, b, 0.01);
    }
    for k in 1..=7 {
        net.link(&format!("card IN{k}"), "GND", LOAD);
    }
    let v = net.solve();
    (1..=7).map(|k| (k.to_string(), v[net.names[&format!("card IN{k}")]])).collect()
}

/// The steps "volts" that a board does not pass.
fn refused(d: &Design, harm: &Harm) -> Vec<String> {
    let mut state = State { logic: false, motor: false, clamp: false };
    let mut out = vec![];
    for r in d.rows(&format!("{HERE}/tests.csv")).iter() {
        match (&r["kind"], &r["what"]) {
            (on @ ("on" | "off"), "logic") => state.logic = on == "on",
            (on @ ("on" | "off"), "motor") => state.motor = on == "on",
            ("load", file) => state.clamp = file.contains("test"),
            ("volts", n) => {
                let v = inputs(d, state, harm)[n].min(TOP);
                if v < r.f("low") - 1e-9 || v > r.f("high") {
                    out.push(format!("{}: {v:.2} V", &r["step"]));
                }
            }
            _ => {}
        }
    }
    out
}

pub fn run(d: &Design) -> Vec<Finding> {
    let sound = refused(d, &Harm::default());
    let mut harms: Vec<(String, Harm)> = vec![];
    for n in ["5V", "3V3", "12V"] {
        for f in [0.0, 0.9, 1.1, 1.8] {
            harms.push((format!("{n} at {:.0} %", 100.0 * f), Harm { rail: Some((n, f)), ..Harm::default() }));
        }
    }
    // resistors between a test pad and something else that the steps with "volts" look at
    let nets = d.rows(&format!("{HERE}/made/netlist.csv"));
    let place = d.rows(&format!("{HERE}/made/place.csv"));
    for n in ["TYPE", "LTB", "LRB", "LRA", "LTA"] {
        let r = nets
            .iter()
            .find(|r| &r["net"] == n && r["part"].starts_with('R') && place.iter().any(|p| p["part"] == r["part"]))
            .expect("a resistor at this pad");
        harms.push((format!("{} missing", &r["part"]), Harm { gone: Some(r["part"].into()), ..Harm::default() }));
    }
    for (a, b) in [("CLAMP", "GND"), ("48V", "GND"), ("TYPE", "3V3"), ("WARN", "GND"), ("WBTP", "GND")] {
        harms.push((format!("{a} touches {b}"), Harm { joined: Some((a, b)), ..Harm::default() }));
    }
    let unseen: Vec<String> = harms.iter().filter(|h| refused(d, &h.1).is_empty()).map(|h| h.0.clone()).collect();
    let high = d
        .rows(&format!("{HERE}/tests.csv"))
        .iter()
        .filter(|r| &r["kind"] == "volts")
        .map(|r| r.f("high"))
        .fold(0.0, f64::max);
    const BASIS: &str = "Kirchhoff: the resistors of made/netlist.csv and load_card.csv in one net of conductors, 94 kOhm at each input of the stand";
    vec![
        none("step_board.stand_sound", "Steps of the test that refuse a sound board", "steps", &sound, 6).basis(BASIS),
        none(
            "step_board.stand_blind",
            "Faults of the supplies and of the pads that the voltages of the test do not notice",
            "faults",
            &unseen,
            6,
        )
        .basis(BASIS)
        .note(format!("{} faults tried", harms.len())),
        most(
            "step_board.stand_range",
            "Highest limit of an input of the stand, which ends at 5 V",
            high,
            "V",
            0.95 * TOP,
        )
        .basis("electronics/D4/tests.csv. Too much voltage must still look different from a good one"),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn two_resistors_share_a_voltage() {
        let mut net = Net { names: BTreeMap::new(), links: vec![], fixed: BTreeMap::new() };
        net.link("a", "b", 3e3);
        net.link("b", "0", 1e3);
        net.link("b", "c", 5e3); // hangs on nothing
        net.hold("a", 8.0);
        net.hold("0", 0.0);
        let v = net.solve();
        assert!((v[net.names["b"]] - 2.0).abs() < 1e-4 && (v[net.names["c"]] - 2.0).abs() < 1e-3);
        assert_eq!((ohm("33 kOhm 1 %"), ohm("2.2 Ohm 2 W"), ohm("Zener diode 12 V")), (Some(33e3), Some(2.2), None));
    }
}
