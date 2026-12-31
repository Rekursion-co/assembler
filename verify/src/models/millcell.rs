//! The mill cell of design/Mill: is every part held, does every screw fit, does anything collide while pallets and
//! cutters change and while the largest blanks are milled? The same checks as for the motor cell.

use super::motorcell::{Cell, shapes, tell};
use crate::judge::{Finding, most, none};
use crate::table::Design;

pub fn run(d: &Design) -> Vec<Finding> {
    look_at(d, 4)
}

fn look_at(d: &Design, limit: usize) -> Vec<Finding> {
    let mut out = shapes(&Cell::of(d, "Mill"), d, "millcell", "mill cell", false, limit).0;
    out.extend(bin_code(d, limit));
    out
}

/// mm in front of the cover of the switch electronics/I1: nearer than 0.4 a crooked tab would touch it, at 1.4 every metal is
/// seen for certain (metal_switch.distance). And mm around the coil that must hold no other metal, electronics/I1/README.md.
const SEES: (f64, f64) = (0.4, 1.4);
const CLEAR: f64 = 8.0;

/// The tab of the chip bin in front of its switch: at the stop, where the bin touches its tube, and as drawn, a little before it.
/// All other metal has to stay away from both coils.
fn bin_code(d: &Design, limit: usize) -> Vec<Finding> {
    let bodies = d.rows("Mill/data/shapes.csv");
    let kinds = d.rows("Mill/data/parts.csv");
    let of = |name: &str| bodies.iter().filter(|r| &r["name"] == name && &r["what"] == "add").collect::<Vec<_>>();
    let low = |name: &str, axis: &str| of(name).iter().map(|r| r.f(axis)).fold(f64::INFINITY, f64::min);
    let high = |name: &str, axis: &str| of(name).iter().map(|r| r.f(axis)).fold(f64::NEG_INFINITY, f64::max);
    let drawn = low("Chip bin tab", "y0") - high("Bin code 1", "y1");
    let stop = drawn - (low("Chip bin", "y0") - high("Chip inlet", "y1"));
    let middle = (SEES.0 + SEES.1) / 2.0;
    let off = (drawn - middle).abs().max((stop - middle).abs());
    let metal = |name: &str| {
        let r = kinds.iter().find(|r| &r["name"] == name);
        !name.starts_with("Bin code") && r.is_some_and(|r| &r["make"] != "print")
    };
    let mut near = Vec::new();
    for n in ["Bin code 1", "Bin code 2"] {
        // the coil lies in the upper end of the tray: 12 mm above the lower end of the part of the board, 7.3 below the top
        let (x, z) = ((low(n, "x0") + high(n, "x1")) / 2.0, high(n, "z1") - 7.3);
        let (from, to) = ([x - 8.8, low(n, "y0") - CLEAR, z - 8.8], [x + 8.8, high(n, "y1") + SEES.0, z + 8.8]);
        for r in bodies.iter().filter(|r| &r["what"] == "add" && metal(&r["name"])) {
            let (a, b, wide) = ([r.f("x0"), r.f("y0"), r.f("z0")], [r.f("x1"), r.f("y1"), r.f("z1")], r.f("r"));
            if (0..3).all(|i| a[i].min(b[i]) - wide < to[i] && a[i].max(b[i]) + wide > from[i]) {
                near.push(format!("{} at {n}", &r["name"]));
            }
        }
    }
    vec![
        most(
            "millcell.bin_code",
            "Tab of the chip bin, how far from the middle of what its switch sees",
            off,
            "mm",
            (SEES.1 - SEES.0) / 2.0,
        )
        .worst(format!("{stop:.1} mm in front of the cover when the bin touches its tube, {drawn:.1} just before"))
        .basis("electronics/I1: every metal is seen up to 1.4 mm"),
        none(
            "millcell.bin_code_clear",
            "Metal beside the tab that a switch of the chip bin could see",
            "bodies",
            &near,
            limit,
        )
        .basis("8 mm behind the coil, electronics/I1/README.md"),
    ]
}

/// Stiffness, vibrations and safe depths, for people who change the design.
pub fn stiff(d: &Design, k: &super::chatter::Machine) {
    use super::chatter::*;
    use std::f64::consts::TAU;
    let c = Cell::of(d, k.folder);
    for t in mills(d).iter().filter(|t| ["E10", "H10X"].contains(&t.id.as_str())) {
        for s in (k.stands)(t) {
            let f = (k.frame)(&c, s, t, &USUAL);
            let um = |v: [f64; 3]| v.map(|x| format!("{:.1}", 1e-6 / x)).join(" ");
            let mut w: Vec<[f64; 4]> = f.swings();
            println!(
                "{} x {:.0} nose {:.0}: N/um at the spindle {}, at the tip {}",
                t.id,
                s.x,
                s.nose,
                um(f.gives(true)),
                um(f.gives(false))
            );
            let z: Vec<_> = w
                .iter()
                .filter(|m| (m[0] / m[3]).powi(2) < 60e6)
                .take(5)
                .map(|m| format!("{:.0} Hz {:.0}", m[0] / TAU, 1e-6 * (m[0] / m[3]).powi(2)))
                .collect();
            println!("    along z: {}", z.join(", "));
            println!(
                "    slowest: {}",
                w.iter().take(6).map(|m| format!("{:.0}", m[0] / TAU)).collect::<Vec<_>>().join(" ")
            );
            w.sort_by(|a, b| ((b[1].hypot(b[2])) / b[0]).total_cmp(&(a[1].hypot(a[2]) / a[0])));
            let show = |m: &[f64; 4]| {
                format!(
                    "{:.0} Hz {:.1}/{:.1} N/um",
                    m[0] / TAU,
                    1e-6 * (m[0] / m[1]).powi(2),
                    1e-6 * (m[0] / m[2]).powi(2)
                )
            };
            for (w, n) in ["x", "y", "z"].iter().enumerate() {
                let list = f.weak(w);
                println!(
                    "    {n}: {}",
                    list.iter().take(7).map(|q| format!("{} {:.0} %", q.0, 100.0 * q.1)).collect::<Vec<_>>().join(", ")
                );
            }
            println!("    softest: {}", w.iter().take(6).map(show).collect::<Vec<_>>().join(", "));
        }
    }
    let mut text = String::from("cutter,metal,rpm,tip,d3,d10,d20,d35,d60,d80,d100\n");
    let (cutters, metals) = (mills_of(d, k.folder), d.rows("Mill/inputs/metals.csv"));
    for mut s in safe(k, &c, d) {
        // what the frame allows, but no more than the spindle can pull
        let t = cutters.iter().find(|t| t.id == s.cutter).expect("a cutter");
        let m = metals.iter().find(|m| m["metal"] == s.metal).expect("a metal");
        let rpm = s.rpm.round();
        s.limit = s.limit.min(super::milling::pulls(d, m, t, rpm, 1.0) / RESERVE);
        s.narrow.iter_mut().for_each(|n| n.1 = n.1.min(super::milling::pulls(d, m, t, rpm, n.0) / RESERVE));
        let row: Vec<_> = s.narrow.iter().map(|n| format!("{:.3}", n.1)).collect();
        text += &format!("{},{},{:.0},{:.3},{},{:.3}\n", s.cutter, s.metal, s.rpm, s.tip, row.join(","), s.limit);
        let narrow = s.narrow.iter().map(|n| format!("{:.0}%: {:.2}", n.0 * 100.0, n.1)).collect::<Vec<_>>().join("  ");
        println!(
            "{:5}{:7}{:7.0} rpm {:6.2} mm of {:.2}   {narrow}",
            s.cutter,
            s.metal,
            s.rpm,
            RESERVE * s.limit,
            s.limit
        );
    }
    std::fs::write(d.path(&format!("{}/data/depths.csv", k.folder)), text).expect("depths.csv");
}

/// Every fault on a line of its own.
pub fn every(d: &Design) -> bool {
    tell(&look_at(d, usize::MAX))
}
