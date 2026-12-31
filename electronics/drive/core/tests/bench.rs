//! What the board learns on the bench, with a motor that follows its field and with one that does not. The real motor with its screw is in ../sim.py.

use drive_core::{Bench, Cal, Counts, Fast, Fault, Input, SETS, Set, Slow, State, learn, sin};

/// A shaft without mass that stands where the field pulls it, on a magnet that lies turned by `off` and has these strengths.
struct Still {
    at: u32,
    off: u32,
    size: (i32, i32),
}

impl Bench for Still {
    fn tick(&mut self, f: &mut Fast, cal: &Cal, set: &Set) {
        // it follows the field: the same angle within a pair of poles, the nearest one
        let el = f.elf as u32 & 0xFFFF;
        let now = (self.at >> 16).wrapping_mul(set.pp as u32) & 0xFFFF;
        let miss = (el.wrapping_sub(now) & 0xFFFF) as i32;
        let miss = if miss > 0x8000 { miss - 0x1_0000 } else { miss };
        self.at = self.at.wrapping_add_signed((miss << 16) / set.pp);
        let (ha, hb) = self.halls();
        f.step(cal, set, &Counts { ia: 1489, ib: 1489, ha, hb, supply: 2700 });
    }

    fn halls(&mut self) -> (i32, i32) {
        let k = self.at.wrapping_add(self.off) >> 22;
        (2060 + ((sin(k + 256) * self.size.0) >> 14), 2030 + ((sin(k) * self.size.1) >> 14))
    }

    fn rods(&mut self) -> [i32; 4] {
        [2048; 4]
    }

    fn vm(&mut self) -> i32 {
        24_000
    }
}

fn set(name: &str) -> Set {
    SETS.iter().find(|s| s.0 == name).unwrap().1
}

#[test]
fn a_magnet_that_lies_turned_gives_the_right_angle() {
    for off in [0, 1 << 29, 3 << 30] {
        let mut b = Still { at: 0, off, size: (480, 310) };
        let cal = learn(&set("m20g"), &mut b, false, (1489, 1489)).unwrap();
        assert!((cal.ha0 - 2060).abs() < 4 && (cal.hb0 - 2030).abs() < 4, "{cal:?}");
        let mut worst = 0;
        for k in 0..64u32 {
            b.at = k << 26;
            let (ha, hb) = b.halls();
            let mut f = Fast::default();
            drive_core::Slow::default().wake(&mut f, &cal, &set("m20g"), ha, hb, &[0; 4], None);
            worst = worst.max((f.est.wrapping_sub(b.at) as i32).unsigned_abs());
        }
        assert!(worst < 1 << 25, "{} of a turn", f64::from(worst) / 4_294_967_296.0); // 2.8 degrees
    }
}

#[test]
fn a_dead_sensor_is_found() {
    for size in [(0, 310), (480, 0)] {
        let got = learn(&set("m36_vacuum"), &mut Still { at: 0, off: 0, size }, false, (1489, 1489));
        assert_eq!(got.unwrap_err(), Fault::Sensor);
    }
}

#[test]
fn a_roll_of_labels_never_ends() {
    let set = set("m20f");
    let (mut f, mut d) = (Fast::default(), Slow::default());
    d.wake(&mut f, &Cal::PLAIN, &set, 3000, 2048, &[0; 4], None);
    f.turn = 70;
    f.size = 4096;
    for _ in 0..150 {
        let o = d.step(&f, &Cal::PLAIN, &set, &Input { vm: 24_000, warm: 40, ..Input::default() });
        f.take(&o);
        assert!(!o.on);
    }
    // 64 turns less, and the place that is wanted is still the one where it stands
    assert_eq!((f.turn, d.state, d.out), (6, State::Rest, 3));
    assert_eq!(d.goal, Cal::PLAIN.place(&set, f.turn, f.est));
}
