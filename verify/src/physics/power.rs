//! What happens in the wires when something goes wrong: short circuits, switching on, and the fuses and breakers behind.

use std::collections::BTreeMap;

use super::values::Values;
use crate::table::Design;

const FUSE: [(f64, f64); 4] = [(1.35, 600.0), (2.0, 5.0), (3.5, 0.5), (6.0, 0.1)]; // ISO 8820-3 blade fuses: current over rating, longest time to open in seconds
const COPPER: f64 = 115.0; // A·√s/mm², copper with PVC, IEC 60364-5-54
const RATED: f64 = 20.0; // A, NDR-480-24
pub const LC1D25_MAKES: f64 = 450.0; // A that the contactor can switch on, data sheet

/// Longest time a blade fuse takes at so many times its rating, straight lines on double logarithmic paper.
pub fn opens_after(times: f64) -> f64 {
    if times < FUSE[0].0 {
        return f64::INFINITY;
    }
    for w in FUSE.windows(2) {
        let ((a, x), (b, y)) = (w[0], w[1]);
        if times <= b {
            return (x.ln() + (y.ln() - x.ln()) * (times / a).ln() / (b / a).ln()).exp();
        }
    }
    FUSE[3].1
}

/// A direct current breaker of characteristic C: up to 60 s at 1.45 times its rating, at once at ten times.
fn trips_after(times: f64) -> f64 {
    if times > 10.0 {
        0.1
    } else if times > 1.45 {
        60.0 * (1.45 / times).powi(4)
    } else {
        f64::INFINITY
    }
}

pub struct Short {
    pub feed: String,
    pub supply: String,
    pub amps: f64,
    pub opens_s: f64,
    pub cable: f64,  // heat in the cable over what it bears
    pub alone: bool, // the fuse opens before the supply gives up and takes its other feeds with it
}

/// A short circuit at the far end of every feed: how hot the cable gets, and whether its fuse opens before the supply gives up.
pub fn shorts(d: &Design, p: &Values) -> Vec<Short> {
    let trip = p.get("supply.trip_s");
    let one = |f: &crate::table::Row| {
        let (area, rating) = (f.f("cable_mm2"), f.f("protection_A"));
        let ohm = 2.0 * 0.0225 * f.f("length_m") / area + 0.02;
        let heater = &f["starts_at"] == "P-H1";
        let rated = if heater { 21.0 } else { RATED }; // RSP-1000-48: 21 A
        let amps = [1.05, 1.3].map(|share| (f.f("volts") / ohm).min(rated * share));
        let time = |i: f64| {
            if f["protection"].contains("breaker") { trips_after(i / rating) } else { opens_after(i / rating) }
        };
        let t = time(amps[0]).max(time(amps[1]));
        let ends = t.min(if heater { 60.0 } else { trip });
        Short {
            feed: f["feed"].into(),
            supply: f["starts_at"].into(),
            amps: amps[1],
            opens_s: t,
            cable: amps[1].powi(2) * ends / (COPPER * area).powi(2),
            alone: t < trip || heater,
        }
    };
    d.rows("Electrical/feeds.csv").iter().map(one).collect()
}

/// All supplies behind the main contactors charge their capacitors at the same moment: A for each phase.
pub fn switch_on(d: &Design, p: &Values) -> BTreeMap<String, f64> {
    let mut phase = BTreeMap::new();
    for r in d.rows("Electrical/circuits.csv").iter().filter(|r| r["contactors"].contains("both")) {
        let amps = match &r["supply"] {
            s if s.contains("480 W") => p.get("supply.inrush_A"),
            s if s.contains("1000 W") => 60.0,
            _ => 10.0,
        };
        *phase.entry(r["phase"].into()).or_default() += amps;
    }
    phase
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_fuse_follows_its_standard() {
        assert_eq!(opens_after(1.0), f64::INFINITY);
        assert!((opens_after(2.0) - 5.0).abs() < 1e-9 && (opens_after(3.5) - 0.5).abs() < 1e-9);
        assert!(opens_after(2.5) < 5.0 && opens_after(2.5) > 0.5);
    }
}
