//! The load cells that the control program of the first line reads: does the whole force go through the cell, does the cell stand it, and
//! can its signal tell a pressed part from an empty nest? Cells that nobody reads must not be bought.

use super::first_line;
use crate::judge::{Finding, Worst, least, most, none};
use crate::table::{Design, Row, found, num};

const POUND: f64 = 4.448; // N
const ZERO: f64 = 500.0; // mV of an FX29 without load
const SPAN: f64 = 4000.0; // mV from no load to full load
const OFF: f64 = 0.03 * SPAN; // mV that zero and slope together may be off, assumed. The seller's page gives 1 % of full load for the slope

/// Full load in N, from the part number of the maker.
fn range(part: &str) -> Option<f64> {
    if let Some(lb) = found(r"^FX293X-\d+[AB]-(\d+)-L$", part) {
        return Some(num(&lb) * POUND);
    }
    found(r"^DYHW-108-H3\.5-(\d+)kg$", part).map(|kg| num(&kg) * 9.81)
}

/// A block between two plates carries the force itself, unless its pocket is open towards one of them.
fn closed(d: &Design, no: &str) -> bool {
    let shapes = d.json("Holders/shapes.json");
    let box_ = |v: &serde_json::Value| -> Vec<f64> {
        v.as_array().map_or(vec![], |a| a.iter().filter_map(|x| x.as_f64()).collect())
    };
    let (block, pocket) = (box_(&shapes[no]["add"][0]), box_(&shapes[no]["cut"][0]));
    let body = box_(&shapes[no]["body"]);
    if block.len() < 6 || pocket.len() < 6 || body.len() < 6 {
        return true; // no shape: nobody has shown the way of the force
    }
    // a button measures along its short side
    let k = (0..3).min_by(|a, b| (body[a + 3] - body[*a]).total_cmp(&(body[b + 3] - body[*b]))).unwrap_or(2);
    pocket[k] > block[k] && pocket[k + 3] < block[k + 3]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let wait = first_line::away(d);
    let choice = d.rows("Parts/choice.csv");
    let watches = d.rows("inputs/watches.csv");
    let axes = d.rows("data/axes.csv");
    let units = d.rows("Units/feeds.csv");
    let holders = d.rows("Holders/holders.csv");
    let here = |r: &&Row| !wait.contains(&r["machine"]);
    let same = |a: &Row, m: &str, item: &str| a["machine"] == *m && a["item"] == *item;
    let (mut path, mut unread) = (vec![], 0.0);
    let (mut strong, mut signal) = (Worst::least(), Worst::least());
    for c in choice.iter().filter(here) {
        let Some(full) = range(&c["part_number"]) else { continue };
        let (m, item) = (&c["machine"], &c["item"]);
        let read = watches.iter().find(|w| &w["machine"] == m && w["signal"].split(" + ").any(|s| s == item));
        let Some(w) = read else {
            unread += c.f("quantity");
            continue;
        };
        let at = format!("{m}, {item}");
        let own = units.iter().any(|u| same(u, m, item) && u["name"].ends_with("_plunger"));
        let held = holders.iter().find(|h| same(h, m, item)).is_none_or(|h| closed(d, &h["no"]));
        if !own && held {
            path.push(format!("{at}: the block round the cell carries the force"));
        }
        let axis = axes.iter().filter(|a| &a["machine"] == m).max_by(|a, b| a.f("force_N").total_cmp(&b.f("force_N")));
        let Some(axis) = axis else { continue };
        let force = axis.f("force_N");
        strong.see(full / force, format!("{at}: {full:.0} N against {force:.0} N of {}", &axis["axis"]));
        let limit = found(r"^(\d+) to", &w["limit"]).map_or(f64::NAN, |t| num(&t));
        let works = found(r"(\d+) N at seat", &axis["force_source"]).map_or(force, |t| num(&t));
        let there = works * SPAN / full;
        signal.see((limit - ZERO) / OFF, format!("{at}: {limit:.0} mV, an empty nest gives {ZERO:.0}"));
        signal.see(
            there / (limit - ZERO + OFF),
            format!("{at}: {:.0} mV at {works:.0} N, limit {limit:.0}", ZERO + there),
        );
    }
    let left_out: f64 = (d.rows("../planning/swaps.csv").iter())
        .filter(|s| &s["state"] == "planned" && range(&s["name"]).is_some() && s.f("new_USD") == 0.0)
        .map(|s| s.f("pieces"))
        .sum();
    vec![
        none("load_cells.path", "Load cells that the program reads and that the force passes by", "cells", &path, 3)
            .basis("Holders/shapes.json, Units/feeds.csv and inputs/watches.csv, machines of the first line"),
        least(
            "load_cells.range",
            "Full load of a cell that is read over the force of its drive",
            strong.value(),
            "x",
            1.5,
        )
        .worst(strong.at)
        .basis("part number of the maker against force_N in data/axes.csv"),
        least(
            "load_cells.signal",
            "Distance of the limit from an empty nest and from a pressed part, over the error of the cell",
            signal.value(),
            "x",
            1.5,
        )
        .worst(signal.at)
        .basis("0.5 to 4.5 V over the full load. Zero and slope 3 % off together, assumed"),
        most(
            "load_cells.unread",
            "Load cells that the first line buys and that no program reads",
            unread - left_out,
            "cells",
            0.0,
        )
        .worst(format!("{unread:.0} on the lists of the machines, {left_out:.0} left out by planning/swaps.csv"))
        .basis("Parts/choice.csv against inputs/watches.csv"),
    ]
}
