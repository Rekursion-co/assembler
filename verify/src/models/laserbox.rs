//! The box of the laser in the motor cell: does light come out, does the beam meet its mirrors and nothing else, does the
//! drawer below stand the beam, can the fibre bend, and do cables and smoke fit through their ducts?
//!
//! The light is followed ray by ray through the shapes of all parts, as a room of matt walls. Where a ray gets out counts
//! with the share of its power that every wall on its way has left.

use std::f64::consts::PI;

use super::motorcell::{Cell, P3, process};
use super::motormaking::waste;
use crate::judge::{Finding, Worst, least, most, none};
use crate::table::{Design, num};

const RAYS: usize = 400_000;
const BOUNCES: usize = 24;
/// Rays that are only followed to the first wall and to the next place. What leaves so early is still bright: one such ray of
/// 400 000 would already be 1 mW, so they need a count of their own.
const SHORT: usize = 4_000_000;
/// What counts as inside: the box and its traps, x0 x1 y0 y1 z0 z1. The rays that leave all of them have come out.
const ROOMS: [[f64; 6]; 9] = [
    [4332.0, 4639.5, 43.0, 493.5, 915.0, 1355.5],
    [4441.0, 4709.0, 492.0, 604.0, 915.0, 1355.5],
    [4446.0, 4704.0, 603.0, 607.6, 1001.0, 1170.2],
    [4352.0, 4448.0, 493.0, 520.5, 927.0, 1066.0],
    [4638.0, 4652.0, 72.0, 168.0, 1052.0, 1328.0],
    [4530.0, 4731.0, 82.0, 118.0, 1282.0, 1318.0],
    [4638.0, 4801.0, 53.0, 103.0, 1210.0, 1260.0],
    [4800.0, 4900.0, 6.0, 105.0, 455.0, 1262.0],
    [4636.0, 4709.0, 525.0, 606.0, 915.0, 927.0],
];

fn inside(p: P3) -> bool {
    ROOMS.iter().any(|r| (0..3).all(|i| p[i] > r[2 * i] - 0.3 && p[i] < r[2 * i + 1] + 0.3))
}

fn along(o: P3, d: P3, t: f64) -> P3 {
    std::array::from_fn(|i| o[i] + d[i] * t)
}

/// Even numbers from 0 to 1, the same in every run.
struct Dice(u64);

impl Dice {
    fn roll(&mut self) -> f64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0 >> 11) as f64 / (1u64 << 53) as f64
    }

    /// A direction as a matt wall with this normal sends it.
    fn matt(&mut self, n: P3) -> P3 {
        let (u, turn) = (self.roll(), 2.0 * PI * self.roll());
        let a = if n[0].abs() > 0.9 { [0.0, 1.0, 0.0] } else { [1.0, 0.0, 0.0] };
        let cross = |a: P3, b: P3| [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
        let t = cross(n, a);
        let long = t.iter().map(|v| v * v).sum::<f64>().sqrt();
        let t = t.map(|v| v / long);
        let b = cross(n, t);
        let (x, y, z) = (u.sqrt() * turn.cos(), u.sqrt() * turn.sin(), (1.0 - u).sqrt());
        std::array::from_fn(|i| t[i] * x + b[i] * y + n[i] * z)
    }
}

/// Share of the light that comes out, and where most of it does.
fn light(d: &Design, c: &Cell) -> (f64, String, usize) {
    let p = |n: &str| process(d, n);
    let notes = d.rows("Motors/data/parts.csv");
    let near: Vec<usize> = (0..c.parts.len())
        .filter(|i| {
            let q = &c.parts[*i];
            q.lo[0] < 4950.0 && q.hi[0] > 4300.0 && q.hi[2] > 450.0 && q.lo[2] < 1360.0
        })
        .collect();
    let back: Vec<f64> = (c.parts.iter())
        .map(|q| {
            let black = notes.iter().any(|r| r["name"] == *q.name && r["note"].contains("black"));
            if black { p("black_share") } else { p("metal_share") }
        })
        .collect();
    // the head stands in the middle of the sheet, the stacking arm beside it
    let at = c.stand(&[("Cut Y", 90.0), ("Stacker turn", 0.0)]);
    // rays, and the walls from which on their light counts and at which they end
    let one = |seed: u64, rays: usize, from: usize, to: usize| -> (f64, usize, (f64, P3)) {
        let (mut dice, mut sum, mut count, mut worst) = (Dice(seed), 0.0, 0, (0.0, [0.0; 3]));
        for _ in 0..rays / 8 {
            let up = dice.roll() < 0.5;
            // from the line that the laser cuts, to all sides of the sheet
            let mut o: P3 = [4372.0 + 56.0 * dice.roll(), 402.0 + 56.0 * dice.roll(), if up { 1040.2 } else { 1039.3 }];
            let mut way = dice.matt([0.0, 0.0, if up { 1.0 } else { -1.0 }]);
            let mut left = 1.0;
            for wall in 0..to {
                let hit = c.first(&at, o, way, &near);
                let t = hit.map_or(3000.0, |h| h.0);
                // the shelf closes the box below, no part of the cell
                let shelf = if way[2] < 0.0 { (915.0 - o[2]) / way[2] } else { f64::INFINITY };
                let on_shelf = shelf > 1e-6 && shelf < t && {
                    let q = along(o, way, shelf);
                    q[1] > 36.0 && q[1] < 864.0
                };
                let t = if on_shelf { shelf } else { t };
                let q = along(o, way, t);
                if !inside(q) {
                    if wall < from {
                        break;
                    }
                    sum += left / rays as f64;
                    count += 1;
                    if left > worst.0 {
                        let steps = (1..400).map(|i| along(o, way, t * i as f64 / 400.0));
                        worst = (left, steps.into_iter().find(|s| !inside(*s)).unwrap_or(q));
                    }
                    break;
                }
                let (n, share) = match hit {
                    _ if on_shelf => ([0.0, 0.0, 1.0], p("metal_share")),
                    Some((_, i, n)) => (n, back[i]),
                    None => break,
                };
                let towards = (0..3).map(|i| n[i] * way[i]).sum::<f64>() > 0.0;
                let n = if towards { n.map(|v| -v) } else { n };
                left *= share;
                o = along(q, n, 1e-5);
                way = dice.matt(n);
            }
        }
        (sum, count, worst)
    };
    let all: Vec<_> = std::thread::scope(|s| {
        let one = &one;
        let runs: Vec<_> = (0..8u64)
            .map(|i| {
                s.spawn(move || {
                    let seed = 0x9E37_79B9_7F4A_7C15 ^ ((i + 1) * 7919);
                    [one(seed, RAYS, 2, BOUNCES), one(seed.rotate_left(17), SHORT, 0, 2)]
                })
            })
            .collect();
        runs.into_iter().flat_map(|r| r.join().unwrap()).collect()
    });
    let sum: f64 = all.iter().map(|a| a.0).sum();
    let count = all.iter().map(|a| a.1).sum();
    let w = all.iter().map(|a| a.2).fold((0.0, [0.0; 3]), |a, b| if b.0 > a.0 { b } else { a });
    (sum, format!("most at x {:.0}, y {:.0}, z {:.0}", w.1[0], w.1[1], w.1[2]), count)
}

/// From mirror to mirror: what stands off its line, and what stands in the beam.
fn beam(d: &Design, c: &Cell) -> Vec<String> {
    let mut bad = vec![];
    let (lens, fixed, bridge, head, nozzle) = (
        c.middle("Collimator"),
        c.middle("Fixed mirror"),
        c.middle("Bridge mirror"),
        c.middle("Head mirror"),
        c.middle("Laser head"),
    );
    for (what, a, b) in [
        ("Fixed mirror beside the axis of the lens", lens[1].hypot(lens[2]), fixed[1].hypot(fixed[2])),
        ("Bridge mirror beside the way along y", fixed[0].hypot(fixed[2]), bridge[0].hypot(bridge[2])),
        ("Head mirror beside the way along x", bridge[1].hypot(bridge[2]), head[1].hypot(head[2])),
        ("Head mirror beside the middle of the head", head[0].hypot(head[1]), nozzle[0].hypot(nozzle[1])),
    ] {
        if (a - b).abs() > 0.3 {
            bad.push(format!("{what} by {:.1} mm", (a - b).abs()));
        }
    }
    let wide = process(d, "lens_in") * angle(d); // half of the beam behind the lens
    let own = ["Collimator", "Fixed mirror", "Bridge mirror", "Head mirror", "Laser head"];
    let others: Vec<usize> = (0..c.parts.len()).filter(|i| !own.contains(&c.parts[*i].name.as_str())).collect();
    for y in [0.0, 30.0, 62.0, 90.0, 124.0] {
        for x in [-32.0, 0.0, 32.0] {
            let at = c.stand(&[("Cut Y", y), ("Cut X", x), ("Stacker turn", 0.0)]);
            let corner = [bridge[0], bridge[1] + y, bridge[2]];
            let end = [head[0] - x, head[1] + y, head[2]];
            for (a, b) in [(lens, fixed), (fixed, corner), (corner, end), (end, [end[0], end[1], nozzle[2]])] {
                let v: P3 = std::array::from_fn(|i| b[i] - a[i]);
                let long = v.iter().map(|q| q * q).sum::<f64>().sqrt();
                let way = v.map(|q| q / long);
                let across = (0..3).filter(|i| way[*i].abs() < 0.5);
                for i in across {
                    for s in [-wide, wide] {
                        let o: P3 = std::array::from_fn(|k| a[k] + if k == i { s } else { 0.0 });
                        if let Some((t, q, _)) = c.first(&at, o, way, &others).filter(|h| h.0 < long) {
                            let name = &c.parts[q].name;
                            bad.push(format!("{name} stands in the beam, {t:.0} mm behind a mirror"));
                        }
                    }
                }
            }
        }
    }
    bad.sort();
    bad.dedup();
    bad
}

/// Half angle of the light behind the end of the fibre.
fn angle(d: &Design) -> f64 {
    let p = |n: &str| process(d, n);
    p("laser_m2") * p("laser_nm") * 1e-6 / (PI * p("laser_core") / 2.0)
}

/// Outside of a cable: cores with their skin lie in a bundle, a screen and a jacket go round it.
fn thick(cores: f64, mm2: f64, screen: bool) -> f64 {
    let core = (4.0 * mm2 / PI).sqrt() * 1.13 + 0.9;
    if cores < 1.5 { core } else { core * 1.2 * cores.sqrt() + 1.4 + if screen { 0.6 } else { 0.0 } }
}

/// Fullest duct of the cables, as a share of its room.
fn ducts(d: &Design, c: &Cell) -> Worst {
    let mut worst = Worst::most();
    let boxes: Vec<(P3, P3)> = c
        .parts
        .iter()
        .filter(|p| p.name == "Riser" || p.name.strip_prefix("Riser ").is_some_and(|n| n.parse::<u8>().is_ok()))
        .map(|p| (p.lo, p.hi))
        .collect();
    let (lo, hi) = c.bounds("Back channel");
    let room = |a: f64, b: f64| (a - 2.0) * (b - 2.0); // sheet of 1 mm all round
    let mut up = vec![0.0; boxes.len()];
    let mut runs: Vec<(f64, f64, f64)> = vec![];
    let devices = d.rows("Motors/electrical/devices.csv");
    for r in d.rows("Motors/electrical/cables.csv").iter() {
        let mm2 = if &r["mm2"] == "cable" { 0.5 } else { num(&r["mm2"]) };
        let area = PI / 4.0 * thick(r.f("cores"), mm2, !r["screen"].is_empty()).powi(2);
        // a wire between two devices of the cabinet has no place in the cell
        let place = [&r["to"], &r["from"]].into_iter().find_map(|n| {
            let row = devices.iter().find(|q| q["name"] == *n);
            let names = row.map_or(vec![n.to_string()], |q| vec![q["part"].to_string(), q["near"].to_string()]);
            names.iter().find_map(|n| c.parts.iter().find(|p| p.name == *n))
        });
        let Some(part) = place.filter(|p| p.hi[2] > 900.0) else { continue };
        let x = ((part.lo[0] + part.hi[0]) / 2.0).clamp(lo[0], hi[0]);
        let mid = |b: &(P3, P3)| (b.0[0] + b.1[0]) / 2.0;
        let i = (0..boxes.len()).min_by(|a, b| (mid(&boxes[*a]) - x).abs().total_cmp(&(mid(&boxes[*b]) - x).abs()));
        let i = i.expect("the motor cell has no riser");
        up[i] += area;
        runs.push((mid(&boxes[i]).min(x), mid(&boxes[i]).max(x), area));
    }
    for (b, a) in boxes.iter().zip(&up) {
        worst.see(a / room(b.1[0] - b.0[0], b.1[1] - b.0[1]), format!("riser at x {:.0}", b.0[0]));
    }
    let across = room(hi[2] - lo[2], hi[1] - lo[1]);
    for x in (lo[0] as i64..hi[0] as i64).step_by(20) {
        let a: f64 = runs.iter().filter(|r| r.0 <= x as f64 && r.1 >= x as f64).map(|r| r.2).sum();
        worst.see(a / across, format!("channel at x {x}"));
    }
    worst
}

pub fn run(d: &Design) -> Vec<Finding> {
    let c = Cell::read(d);
    let p = |n: &str| process(d, n);
    let watts = p("laser_full_W");
    let mut out = vec![];
    if d.wants("laserbox.light") {
        let (share, at, count) = light(d, &c);
        out.push(
            most("laserbox.light", "Light of the laser that comes out of its closed box", share * watts * 1e3, "mW", p("class1_mW") / 10.0)
                .worst(at)
                .basis(format!("{RAYS} rays from the cut and {SHORT} up to their second wall, {count} come out with what the walls leave of them. The source at its full {watts:.0} W and no sheet that takes any of it. The limit is a tenth of class 1 after IEC 60825-1 at 1080 nm"))
                .note("Matt paint that sends back 15 %. Flat sheets that touch by calculation may gape in the shop: a laser safety officer measures at every seam before anybody works beside it"),
        );
    }
    out.push(
        none("laserbox.beam", "Mirrors beside the beam, and parts in it", "faults", &beam(d, &c), 6)
            .basis("four stretches of the beam with 15 places of the head"),
    );
    // the beam opens again below its focus
    let (plate, strip) = (c.bounds("Drawer floor"), c.middle("Strip")[2]);
    let half = p("lens_in") * angle(d) / p("lens_out") * (strip - plate.1[2]);
    let (deep, k) = ((plate.1[2] - plate.0[2]) * 1e-3, 170.0);
    let taken = watts * p("metal_takes");
    let wide = (plate.1[0] - plate.0[0]) / 2.0;
    let far = taken / (2.0 * PI * k * deep) * (wide / half).ln() + taken / (4.0 * k * half * 1e-3);
    let kg = c.parts.iter().filter(|q| q.name == "Drawer floor").map(|q| q.kg).sum::<f64>();
    let hot = 25.0 + far + taken * p("beam_stays_s") / (kg * 900.0);
    out.push(
        most("laserbox.stop", "Floor of the scrap drawer while the beam stands still on it", hot, "°C", 400.0)
            .worst(format!("spot of {:.0} mm, {watts:.0} W for {:.0} s", 2.0 * half, p("beam_stays_s")))
            .basis("heat that spreads in a plate of EN AW-6082, which begins to melt at 555 °C"),
    );
    // both moving mirrors tilt with their carriages. A mirror turns the beam by twice its own angle
    let shift = 2.0 * p("stage_tilt_mrad") * 1e-3 * p("lens_out") * 2f64.sqrt();
    out.push(
        least(
            "laserbox.tilt",
            "Stock left for the grinder over the error that tilting mirrors make in the cut",
            p("grind_stock") / shift,
            "x",
            1.5,
        )
        .worst(format!("{shift:.3} mm"))
        .basis("tilt of the rail blocks on the way, times the focal length of the lens in the head"),
    );
    let room = c.bounds("Laser fibre").1[0] - 5.0 - c.bounds("Collimator").1[0] - p("plug_mm");
    out.push(
        least("laserbox.bend", "Room for the bend of the fibre behind its plug", room, "mm", p("fibre_bend_mm"))
            .basis("x from the end of the plug to the way down behind the press")
            .note("The maker of the laser has to state the smallest bend"),
    );
    let ducts = ducts(d, &c);
    out.push(
        most("laserbox.ducts", "Fullest duct of the cables of the motor cell", ducts.value(), "of its room", 0.6)
            .worst(ducts.at)
            .basis("outside of each cable from its cores, table electrical/cables.csv"),
    );
    let (door, leaf) = (c.bounds("Door frame"), c.bounds("Door leaf"));
    let open = (leaf.1[0] - leaf.0[0] - 9.0).min(door.1[0] - door.0[0]) * (leaf.1[2] - leaf.0[2] - 10.0) * 1e-6;
    let sucks: f64 = (d.rows("Motors/inputs/air.csv").iter())
        .filter(|r| &r["duty"] == "smoke")
        .map(|r| r.f("flow_m3_h"))
        .fold(0.0, f64::max);
    out.push(
        least(
            "laserbox.smoke",
            "Air that is sucked from the box over what holds the smoke back at the open door",
            sucks / 3600.0 / (open * p("door_air_m_s")),
            "x",
            1.0,
        )
        .worst(format!("{sucks:.0} m³/h, door of {:.0} cm²", open * 1e4))
        .basis("0.2 m/s inwards. The fan itself: fast.fan_air"),
    );
    // sheets of a motor leave a grid and two rings of waste
    let mut full = Worst::least();
    let tray = c.bounds("Scrap drawer");
    let litres = (0..3).map(|i| tray.1[i] - tray.0[i] - 2.0).product::<f64>();
    for (motor, waste) in waste(d) {
        full.see(litres * p("scrap_fill") / waste, motor);
    }
    out.push(
        least("laserbox.drawer", "Motors until the scrap drawer is full", full.value(), "motors", 1.0)
            .worst(full.at)
            .basis("loose scrap that fills 15 % of its room"),
    );
    out.retain(|f| d.wants(&f.id));
    out
}
