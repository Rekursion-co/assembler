//! Cameras: lens, distance, sharpness and fineness. Calculated from the tables only, with the lens equation, not with the program that made the tables.

use std::collections::{BTreeMap, HashMap};

use crate::judge::{Finding, Worst, least, most, none, round};
use crate::table::{Design, Row, num, re};

const CHIP: [(&str, f64); 2] = [("IMX335-USB", 5.18), ("IMX708-M12", 6.45)]; // width of the sensor, mm: 2592 pixels of 2.0 um, 4608 of 1.4 um
const FRONT: f64 = 7.0; // front of the lens to its main plane, mm. Assumed for M12 lenses
const WITH_CAMERA: &str = "lens of the camera";

fn check(r: &Row) -> String {
    format!("{} {} {}", &r["machine"], &r["camera"], &r["check"])
}

/// Width of the picture from focal length and distance: 1/f = 1/a + 1/b.
fn picture(d: &Design) -> Finding {
    let mut want: BTreeMap<String, Vec<f64>> = BTreeMap::new();
    for r in d.rows("Control/vision.csv").iter() {
        want.entry(format!("{} {}", &r["machine"], &r["camera"])).or_default().push(r.f("sees_mm"));
    }
    let mut worst = Worst::most();
    for c in d.rows("Parts/lenses.csv").iter() {
        let (f, a) = (c.f("focal_mm"), c.f("distance_mm") + FRONT);
        let chip = CHIP.iter().find(|x| x.0 == &c["body"]).expect("camera body").1;
        let width = chip * (a - f) / f;
        let name = format!("{} {}", &c["machine"], &c["camera"]);
        for w in want.remove(&name).unwrap_or(vec![0.001]) {
            worst.see(100.0 * (width - w).abs() / w, format!("{name}: {width:.1} mm, wanted {w} mm"));
        }
    }
    if let Some(first) = want.keys().next() {
        worst.see(999.0, format!("{} cameras have no lens, first {first}", want.len()));
    }
    most(
        "vision.lens_picture",
        "Does each camera see as much as its check needs?",
        worst.value().map(|v| round(v, 1)),
        "% off",
        12.0,
    )
    .worst(worst.at)
    .basis("lens equation, Parts/lenses.csv against Control/vision.csv")
}

/// Every lens of the table is on the buying list, and no camera gets a lens nobody chose.
fn ordered(d: &Design) -> Finding {
    let mut short: BTreeMap<String, f64> = BTreeMap::new();
    for c in d.rows("Parts/lenses.csv").iter().filter(|c| &c["lens"] != WITH_CAMERA) {
        *short.entry(c["lens"].into()).or_default() += 1.0;
    }
    for r in d.rows("Parts/order.csv").iter() {
        if let Some(n) = short.get_mut(&r["part_number"]) {
            *n -= r.f("quantity");
        }
    }
    short.retain(|_, n| *n > 0.0);
    let names: Vec<String> = short.iter().map(|(k, n)| format!("{n} x {k}")).collect();
    most(
        "vision.lens_ordered",
        "Is every chosen lens on the buying list?",
        short.values().sum::<f64>(),
        "lenses missing",
        0.0,
    )
    .worst(names.join(", "))
    .basis("Parts/lenses.csv against Parts/order.csv")
}

/// Every camera check has a target that src/sight.py found in the picture.
fn targets(d: &Design) -> Finding {
    let sight = d.rows("Control/sight.csv");
    let seen: HashMap<String, &str> =
        sight.iter().filter(|r| &r["list"] == "work").map(|r| (check(r), &r["result"])).collect();
    let bad: Vec<String> =
        (d.rows("Control/vision.csv").iter().map(check)).filter(|k| seen.get(k) != Some(&"in the picture")).collect();
    none("vision.targets", "How many camera checks do not see their target?", "checks", &bad, 1)
        .basis("Control/sight.csv against Control/vision.csv")
}

/// Distance of the target at every step against the depth of field.
fn sharp(d: &Design) -> Finding {
    let mut worst = Worst::most();
    for r in d.rows("Control/sight.csv").iter() {
        let away = (re(r"[\d.]+").find_iter(&r["found_mm"]))
            .map(|v| (num(v.as_str()) - r.f("distance_mm")).abs())
            .fold(0.0, f64::max);
        worst.see(away - r.f("sharp_mm"), check(r));
    }
    most(
        "vision.sharp",
        "How far outside the sharp range does a target come?",
        worst.value().map(|v| round(v, 2)),
        "mm",
        0.06,
    )
    .worst(worst.at)
    .basis("depth of field for a blur of three pixels. One camera at one distance only")
}

/// A round mark or an edge can be found to a tenth of a pixel. The limit of the check must be well above that.
fn fine(d: &Design) -> Finding {
    let see: HashMap<String, f64> = d.rows("Control/sight.csv").iter().map(|r| (check(r), r.f("sees_mm"))).collect();
    let mut worst = Worst::least();
    for r in d.rows("Control/vision.csv").iter() {
        if ["mark", "window", "width", "gauge"].contains(&&r["tool"]) {
            worst.see(r.f("tol") / (see[&check(r)] / 2592.0), check(r));
        }
    }
    least(
        "vision.fine",
        "How many pixels wide is the smallest limit of a measuring camera?",
        worst.value().map(|v| round(v, 2)),
        "pixels",
        0.5,
    )
    .worst(worst.at)
    .basis("edges are found to 0.1 pixel, five times safety")
}

pub fn run(d: &Design) -> Vec<Finding> {
    vec![picture(d), ordered(d), targets(d), sharp(d), fine(d)]
}
