//! Once, on the test bench: how the Hall sensors stand to the magnet of the shaft, where the stops are and what the sensors of the rod say in every turn.

use crate::{Cal, Fast, Set, Slow, sin};

/// The board on its motor. `tick` waits for the next step and does it.
pub trait Bench {
    fn tick(&mut self, f: &mut Fast, cal: &Cal, set: &Set);
    fn halls(&mut self) -> (i32, i32);
    fn rods(&mut self) -> [i32; 4];
    /// mV at the bridges.
    fn vm(&mut self) -> i32;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Fault {
    /// A Hall sensor of the shaft or its magnet is missing.
    Sensor = 1,
    /// The way between the stops is not as long as it has to be.
    Stroke = 2,
    /// Two wires of the motor are changed over: learn again with `swap`.
    Wires = 3,
    /// No field at the sensors of the rod.
    Magnets = 4,
}

fn power(f: &mut Fast, vm: i32) {
    (f.kv, f.lim) = (crate::FULL * 65_536 / vm.max(4000), (vm * 118) >> 8);
}

/// The board turns the field of its motor by itself, four turns each way. An actuator and a gripper then go to both of their stops.
pub fn learn(set: &Set, bench: &mut impl Bench, swap: bool, zero: (i32, i32)) -> Result<Cal, Fault> {
    let mut cal = Cal { swap, ..Cal::PLAIN };
    let mut f = Fast { oa: zero.0, ob: zero.1, forced: true, on: true, ..Fast::default() };
    power(&mut f, bench.vm());
    let mut sums = [0i32; 6];
    let step = (4i64 << 28) as i32 / 1000; // 4 turns a second, 16 steps in a ms
    let (mut e, mut count) = (0u32, 0);
    for i in 0..2250 {
        let way = if i < 200 {
            0
        } else if i < 1200 {
            1
        } else if i < 1250 {
            0
        } else {
            -1
        };
        f.idr = set.i_learn_mA * i.min(200) / 200;
        for _ in 0..16 {
            e = e.wrapping_add_signed(way * step);
            f.elf = ((e >> 16) as i32 * set.pp) & 0xFFFF;
            bench.tick(&mut f, &cal, set);
        }
        if way == 0 {
            continue;
        }
        let (ha, hb) = bench.halls();
        let (s, c) = (sin(e >> 22), sin((e >> 22) + 256));
        let new = [ha * 64, hb * 64, (ha * c) >> 8, (ha * s) >> 8, (hb * c) >> 8, (hb * s) >> 8];
        sums.iter_mut().zip(new).for_each(|(a, b)| *a += b);
        count += 1;
    }
    (cal.ha0, cal.hb0) = (sums[0] / (count * 64), sums[1] / (count * 64));
    let [a1, a2, b1, b2] = [2, 3, 4, 5].map(|k| i64::from(sums[k] / count) << 1); // 64 times the counts of the converter
    let det = a1 * b2 - a2 * b1;
    if det.abs() < 4096 * 2500 {
        return Err(Fault::Sensor);
    }
    cal.m = [b2, -a2, -b1, a1].map(|v| (v * 4096 * 1024 * 64 / det) as i32);
    if set.lead_um == 0 || set.kind == 3 || set.kind == 0 && set.rods == 0 {
        return Ok(cal);
    }
    // in to the stop, then out to the other one, with a part of the current
    let (ha, hb) = bench.halls();
    let rods = bench.rods();
    f = Fast { oa: zero.0, ob: zero.1, ..Fast::default() };
    Slow::default().wake(&mut f, &cal, set, ha, hb, &rods, None);
    let cap = (set.i_learn_mA * 5) >> 3;
    let mut seen = cal.tab;
    let (mut first, mut begin, mut start) = (0, 0u32, [0; 4]);
    for way in [-1, 1] {
        let (mut still, mut iw, mut t) = (0, 0, 0);
        let mut last = f.turn;
        while still < 200 {
            if t > 6000 {
                return Err(Fault::Stroke);
            }
            t += 1;
            power(&mut f, bench.vm());
            let ew = way * 6000 - (f.w >> 10);
            iw = (iw + ew * set.ki_w).clamp(-cap << 8, cap << 8);
            f.iqr = ((ew * set.kp_w + iw) >> 8).clamp(-cap, cap);
            f.on = true;
            for _ in 0..16 {
                bench.tick(&mut f, &cal, set);
                if way > 0 && f.turn != last {
                    if let Some(row) = usize::try_from(f.turn - first).ok().and_then(|n| seen.get_mut(n)) {
                        *row = bench.rods().map(|v| v as i16);
                    }
                    last = f.turn;
                }
            }
            still = if (f.w >> 10).abs() < 250 { still + 1 } else { 0 };
        }
        (f.on, f.iqr) = (false, 0);
        for _ in 0..800 {
            bench.tick(&mut f, &cal, set);
        }
        if way < 0 {
            (first, begin, start) = (f.turn, f.est, bench.rods());
            cal.home = cal.place(set, f.turn, f.est);
        }
    }
    let (long, end) = (cal.place(set, f.turn, f.est), bench.rods());
    cal.turns = f.turn - first;
    cal.home += (long - set.stroke_um) / 2 - first * set.lead_um;
    if set.rods == 0 {
        return if (long - set.stroke_um).abs() > 300 { Err(Fault::Stroke) } else { Ok(cal) };
    }
    // with the rod in, its two magnets stand beside the first sensor. If not, two wires of the motor are changed over
    let k = if set.rods & 1 == 1 { 0 } else { 2 };
    let (a, b) = ((start[k] - 2048).abs(), (end[k] - 2048).abs());
    if a.max(b) < 300 {
        return Err(Fault::Magnets);
    }
    if a < b {
        return Err(Fault::Wires);
    }
    if long < set.stroke_um + 200 || cal.turns > 80 {
        return Err(Fault::Stroke);
    }
    // the rod sees only a part of the first turn and of the last one: the table goes on in a straight line from what was seen at the stops
    let line = |a: [i16; 4], stop: [i32; 4], part: i32| -> [i16; 4] {
        core::array::from_fn(|k| {
            let v = i32::from(a[k]);
            (v + ((stop[k] - v) * 256 / part.max(32)).clamp(-2000, 2000)) as i16
        })
    };
    let n = cal.turns as usize;
    (seen[0], seen[n + 1]) =
        (line(seen[1], start, 256 - (begin >> 24) as i32), line(seen[n], end, (f.est >> 24) as i32));
    cal.tab = seen;
    Ok(cal)
}
