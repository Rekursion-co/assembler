//! Is there room for the rail board R1 where the small boxes of a rail stand today?
//! The boxes of all machines are put into the factory here again, without the program that chose the places.

use std::collections::BTreeMap;

use crate::judge::{Finding, none};
use crate::table::{Design, Row, array, floats, num};

type Box3 = [[f64; 3]; 2];
const BOARD: [f64; 3] = [164.0, 124.0, 50.0]; // board 160 x 120 with 2 mm around it. High: spacers, board, socket of 12 mm, plug and the bend of its wires

fn three(v: &[f64]) -> [f64; 3] {
    [v[0], v[1], v[2]]
}

/// Where a machine stands: turned by 90 degrees or not, mirrored or not.
struct Place {
    turned: bool,
    offset: [f64; 3],
    sign: [f64; 3],
    mount: [f64; 3],
}

impl Place {
    fn point(&self, p: [f64; 3]) -> [f64; 3] {
        let q: [f64; 3] = std::array::from_fn(|k| p[k] * self.sign[k] + self.mount[k]);
        let q = if self.turned { [-q[1], q[0], q[2]] } else { q };
        std::array::from_fn(|k| q[k] + self.offset[k])
    }

    fn body(&self, low: [f64; 3], high: [f64; 3]) -> Box3 {
        let (a, b) = (self.point(low), self.point(high));
        [std::array::from_fn(|k| a[k].min(b[k])), std::array::from_fn(|k| a[k].max(b[k]))]
    }
}

fn places(d: &Design) -> BTreeMap<String, Place> {
    let run = d.json("study/R7/run.json");
    let mounts = d.json("study/R6/Landing/mount.json");
    let moved = d.json("data/layout.json");
    let mut out = BTreeMap::new();
    for (n, t) in run["transforms"].as_object().expect("the places of the machines") {
        let m = &mounts[n];
        if m.is_null() {
            continue;
        }
        let new = &moved[n];
        let or = |a: &serde_json::Value, b: &serde_json::Value| three(&floats(if new.is_null() { b } else { a }));
        out.insert(
            n.clone(),
            Place {
                turned: t["yaw"].as_f64().is_some_and(|y| y != 0.0),
                offset: or(&new["offset"], &t["offset"]),
                sign: or(&new["sign"], &m["sign"]),
                mount: or(&new["mount"], &m["offset"]),
            },
        );
    }
    out
}

/// Everything that stands or moves in the factory: machines with all their recorded places, motors, frame, aisle and ways of the work pieces.
fn bodies(d: &Design) -> Vec<(String, Box3)> {
    let source = d.json("data/source.json");
    let places = places(d);
    let swept = |q: &serde_json::Value, group: &str| -> Box3 {
        let mut w = [[f64::MAX; 3], [f64::MIN; 3]];
        for p in array(&q["poses"]) {
            let v = if p[group].is_null() { vec![0.0; 3] } else { floats(&p[group]) };
            for k in 0..3 {
                w[0][k] = w[0][k].min(v[k]);
                w[1][k] = w[1][k].max(v[k]);
            }
        }
        if w[0][0] == f64::MAX { [[0.0; 3]; 2] } else { w }
    };
    let around = |c: [f64; 3], s: [f64; 3], w: Box3| {
        let low = std::array::from_fn(|k| c[k] - s[k] / 2.0 + w[0][k]);
        let high = std::array::from_fn(|k| c[k] + s[k] / 2.0 + w[1][k]);
        (low, high)
    };
    let mut out = vec![];
    for (n, place) in &places {
        let q = &source[if n.starts_with("N02") { "N02" } else { n }];
        if q.is_null() {
            continue;
        }
        for p in array(&q["parts"]) {
            let w = swept(q, p["group"].as_str().unwrap_or("fixed"));
            let (a, b) = around(three(&floats(&p["centre"])), three(&floats(&p["size"])), w);
            out.push((format!("{n} {}", p["name"].as_str().unwrap_or("")), place.body(a, b)));
        }
    }
    for r in d.rows("data/motor_space.csv").iter().filter(|r| !r["box"].is_empty()) {
        let (q, m) = (&source[&r["machine"]], &r["machine"]);
        let Some(place) = places.get(m) else { continue };
        let first = r["item"].split(" + ").next().unwrap_or("");
        let group = if r["group"].is_empty() {
            let own = array(&q["parts"]).iter().find(|p| p["name"].as_str() == Some(first));
            own.and_then(|p| p["group"].as_str()).unwrap_or("fixed").to_string()
        } else {
            r["group"].to_string()
        };
        let c: Vec<f64> = r["centre"].split(' ').map(num).collect();
        let s: Vec<f64> = r["box"].split('x').map(num).collect();
        let (a, b) = around(three(&c), three(&s), swept(q, &group));
        out.push((format!("{m} motor {first}"), place.body(a, b)));
    }
    for r in array(&d.json("data/frame_source.json")) {
        let v: Vec<f64> = array(r)[1..7].iter().map(|x| x.as_f64().expect("a number")).collect();
        let name = r[0].as_str().unwrap_or("frame").to_string();
        out.push((name, [three(&v), [v[0] + v[3], v[1] + v[4], v[2] + v[5]]]));
    }
    let lanes = d.json("data/lanes.json");
    let ways = lanes["way"].as_object().expect("ways").iter().map(|(n, w)| (n.clone(), w));
    for (n, w) in ways.chain([("aisle".to_string(), &lanes["aisle"])]) {
        out.push((format!("way {n}"), [three(&floats(&w[0])), three(&floats(&w[1]))]));
    }
    out
}

/// Can n boards lie in a box: side by side, end to end or one above the other, with 2 mm around each?
fn holds(size: [f64; 3], n: usize) -> bool {
    let ways = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
    ways.iter().any(|w| (0..3).map(|k| (size[w[k]] / BOARD[k]).floor()).product::<f64>() >= n as f64)
}

fn at(r: &Row) -> Box3 {
    let low = [r.f("x"), r.f("y"), r.f("z")];
    let s: Vec<f64> = r["box"].split('x').map(num).collect();
    [low, std::array::from_fn(|k| low[k] + s[k])]
}

pub fn run(d: &Design) -> Vec<Finding> {
    let rails = d.rows("Electrical/rails.csv");
    let own = d.rows("../electronics/R1/room.csv");
    let boards = d.rows("../electronics/R1/boards.csv");
    let all = bodies(d);
    let mut wrong = vec![];
    for r in rails.iter() {
        let n = boards.iter().filter(|b| b["rail"] == r["rail"]).count();
        let Some(new) = own.iter().find(|n| n["rail"] == r["rail"]) else {
            wrong.push(format!("{} has no place", &r["rail"]));
            continue;
        };
        let mine = at(new);
        if n == 0 || !holds(std::array::from_fn(|k| mine[1][k] - mine[0][k]), n) {
            wrong.push(format!("{}: {} is too small for {n} boards", &r["rail"], &new["box"]));
        }
        let meets = |b: &Box3| (0..3).all(|k| mine[0][k] < b[1][k] - 0.5 && mine[1][k] > b[0][k] + 0.5);
        let others =
            own.iter().filter(|o| o["rail"] != r["rail"]).map(|o| (format!("the box of {}", &o["rail"]), at(o)));
        if let Some((name, _)) = all.iter().cloned().chain(others).find(|(_, b)| meets(b)) {
            wrong.push(format!("{} hits {name}", &r["rail"]));
        }
    }
    vec![
        none("rail_board.room", "Rails without a free place for their boards", "rails", &wrong, 4)
            .basis("electronics/R1/room.csv against all machines in every recorded place, motors, frame, ways and each other")
            .note(format!("{} bodies looked at. Bought modules that stay need the rest of the old box.", all.len())),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{faults, judge::Status};

    #[test]
    fn a_board_without_room_is_noticed() {
        let d = Design::here();
        let f = &run(&d)[0];
        println!("{}\n{}", f.line(), f.note);
        assert_eq!(f.status, Status::Pass, "{}", f.worst);
        let mine: Vec<_> = faults::list().into_iter().filter(|f| f.notices == "rail_board.room").collect();
        assert_eq!(mine.len(), 2);
        for f in mine {
            assert_eq!(run(&d.with(f.table, f.change.clone()))[0].status, Status::Fail, "not noticed: {}", f.name);
        }
    }
}
