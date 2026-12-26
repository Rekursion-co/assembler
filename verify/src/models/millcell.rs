//! The mill cell of design/Mill: is every part held, does every screw fit, does anything collide while pallets and
//! cutters change and while the largest blanks are milled? The same checks as for the motor cell.

use super::motorcell::{Cell, shapes};
use crate::judge::{Finding, Status};
use crate::table::Design;

pub fn run(d: &Design) -> Vec<Finding> {
    look_at(d, 4)
}

fn look_at(d: &Design, limit: usize) -> Vec<Finding> {
    shapes(&Cell::of(d, "Mill"), d, "millcell", "mill cell", false, limit).0
}

/// Stiffness, vibrations and safe depths, for people who change the design.
pub fn stiff(d: &Design) {
    use super::chatter::*;
    use std::f64::consts::TAU;
    let c = Cell::of(d, "Mill");
    for t in mills(d).iter().filter(|t| ["E10", "H10X"].contains(&t.id.as_str())) {
        for s in stands(t) {
            let f = frame(&c, s, t, &USUAL);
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
    for s in safe(&c, d) {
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
    std::fs::write(d.path("Mill/data/depths.csv"), text).expect("depths.csv");
}

/// Every fault on a line of its own.
pub fn every(d: &Design) -> bool {
    let all = look_at(d, usize::MAX);
    for f in &all {
        println!("{}", f.line());
        if f.status == Status::Fail {
            f.worst.split(", ").for_each(|w| println!("    {w}"));
        }
    }
    all.iter().all(|f| f.status == Status::Pass)
}
