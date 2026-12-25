//! What the control program is told: machines, axes, moves. Read from Control/plant.json and products.json.

use std::collections::BTreeMap;

use serde_json::Value;

use crate::table::{Design, array, floats, num, text};

pub struct Axis {
    pub name: String,
    pub servo: bool,
    pub drives: Vec<String>,
    pub per_mm: f64,
    pub limits: [f64; 2],
    pub feed: bool, // starts at zero in every move: a roll, a belt
    pub speed: f64, // mm/s at full power of a small actuator, 0 if none is listed
}

pub struct Move {
    pub to: Vec<(String, f64)>,
    pub seconds: f64,
}

pub struct Machine {
    pub axes: BTreeMap<String, Axis>,
    pub moves: BTreeMap<String, Vec<Move>>,
    pub products: Vec<String>, // lists that the real machine may run, beside nominal
    pub outputs: Vec<(String, u32, String)>, // module, channel, use
    pub heaters: Vec<(String, Value)>,
    pub levels: Vec<(String, u32)>, // inputs that measure the vacuum
}

pub struct Plan {
    pub machines: BTreeMap<String, Machine>,
}

impl Machine {
    fn read(m: &Value, more: &Value) -> Machine {
        let empty = serde_json::Map::new();
        let map = |v: &'_ Value| v.as_object().cloned().unwrap_or(empty.clone());
        let axes = map(&m["axes"]).into_iter().map(|(name, x)| {
            let l = floats(&x["limits"]);
            let a = Axis {
                servo: text(&x["kind"]) == "servo",
                drives: array(&x["drives"]).iter().map(|d| text(d).to_string()).collect(),
                per_mm: x["per_mm"].as_f64().unwrap_or(1.0),
                limits: [l[0], l[1]],
                feed: x["feed"].as_bool().unwrap_or(false)
                    || x["feed"].is_object()
                    || x["feed"].as_f64().is_some_and(|v| v != 0.0),
                speed: x["speed"].as_f64().unwrap_or(0.0),
                name: name.clone(),
            };
            (name, a)
        });
        let mut moves = BTreeMap::new();
        for source in [&m["moves"], &more["moves"]] {
            for (job, list) in map(source) {
                let one = |q: &Value| Move {
                    to: map(&q["to"]).iter().map(|(a, z)| (a.clone(), z.as_f64().unwrap())).collect(),
                    seconds: q["seconds"].as_f64().unwrap_or(0.0),
                };
                moves.insert(job, array(&list).iter().map(one).collect());
            }
        }
        let outputs = array(&m["outputs"])
            .iter()
            .map(|o| (as_text(&o["slot"]), num(&as_text(&o["channel"])) as u32, text(&o["use"]).to_string()));
        // a vacuum sensor is the level that belongs to an order for the vacuum valve
        let outputs: Vec<(String, u32, String)> = outputs.collect();
        let valve = |slot: &str, c: u32| outputs.iter().any(|o| o.0 == slot && o.1 == c && o.2 == "Vacuum valve");
        let mut levels = vec![];
        for source in [&m["acts"], &more["acts"]] {
            for r in map(source)
                .values()
                .flat_map(|l| map(l).into_values().collect::<Vec<_>>())
                .flat_map(|l| array(&l).to_vec())
            {
                let (out, level) = (array(&r["out"]), array(&r["level"]));
                if out.len() == 2 && level.len() == 2 && valve(&as_text(&out[0]), out[1].as_u64().unwrap_or(0) as u32) {
                    let l = (as_text(&level[0]), level[1].as_u64().unwrap() as u32);
                    if !levels.contains(&l) {
                        levels.push(l);
                    }
                }
            }
        }
        let products = [&m["products"], &more["products"]];
        Machine {
            axes: axes.collect(),
            moves,
            products: products.iter().flat_map(|p| array(p)).map(|p| text(p).to_string()).collect(),
            heaters: map(&m["heaters"]).into_iter().collect(),
            outputs,
            levels,
        }
    }
}

/// A number or a text, as text.
pub fn as_text(v: &Value) -> String {
    v.as_str().map_or_else(|| v.to_string(), String::from)
}

impl Plan {
    /// names: the machines to take, all if there are none.
    pub fn read(d: &Design, names: &[String]) -> Plan {
        let (plant, made) = (d.json("Control/plant.json"), d.json("Control/products.json"));
        let machines = (plant["machines"].as_object().expect("machines of the plan").iter())
            .filter(|(m, _)| names.is_empty() || names.contains(m))
            .map(|(m, q)| (m.clone(), Machine::read(q, &made[m])))
            .collect();
        Plan { machines }
    }
}
