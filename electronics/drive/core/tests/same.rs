//! The program and its twin `../program.mjs` have to agree on every number. `python ../sim.py` writes same.txt with a shaft that turns, a rod, noise, a cut of the supply,
//! a trip, a hot chip, dead sensors and a motor that stands.

use drive_core::{Cal, Counts, Fast, Input, Set, Slow, TURNS, angle};

fn set(v: &[i64]) -> Set {
    let n = |k: usize| v[k] as i32;
    Set {
        kind: n(0),
        run_wire: n(1) != 0,
        brake: n(2) != 0,
        hold: n(3) != 0,
        rods: n(4),
        pp: n(5),
        lead_um: n(6),
        stroke_um: n(7),
        near_um: n(8),
        again_um: n(9),
        speed: n(10),
        ramp: n(11),
        i_max_mA: n(12),
        i_shut_mA: n(13),
        i_in_mA: n(14),
        v_min_mV: n(15),
        kp_i: n(16),
        ki_i: n(17),
        kp_w: n(18),
        ki_w: n(19),
        stall_ms: n(20),
        pause_ms: n(21),
        i_learn_mA: n(22),
    } // fmt: skip
}

#[test]
fn the_same_numbers_as_the_simulation() {
    let (mut s, mut cal, mut row) = (None, Cal::PLAIN, 0);
    let (mut f, mut d) = (Fast::default(), Slow::default());
    let (mut looked, mut wrong) = (0, Vec::new());
    for (i, l) in include_str!("same.txt").lines().enumerate() {
        let mut words = l.split(' ');
        let what = words.next().unwrap();
        if what == "n" {
            words.next();
        }
        let v: Vec<i64> = words.map(|x| x.parse().unwrap()).collect();
        let n = |k: usize| v[k] as i32;
        let mut same = |mine: Vec<i64>, table: &[i64]| {
            looked += 1;
            if mine != table {
                wrong.push(format!("line {}: {what}\n  here  {mine:?}\n  table {table:?}", i + 1));
            }
        };
        match what {
            "a" => same(vec![angle(n(0), n(1)).into()], &v[2..]),
            "n" => s = Some(set(&v)),
            "s" => {
                cal = Cal {
                    ha0: n(0),
                    hb0: n(1),
                    m: [n(2), n(3), n(4), n(5)],
                    home: n(6),
                    turns: n(7),
                    swap: n(8) != 0,
                    label: n(9),
                    ..Cal::PLAIN
                };
                row = 0;
            }
            "t" => {
                assert!(row < TURNS);
                cal.tab[row] = std::array::from_fn(|k| n(k) as i16);
                row += 1;
            }
            "w" => {
                (f, d) = (Fast::default(), Slow::default());
                d.wake(
                    &mut f,
                    &cal,
                    s.as_ref().unwrap(),
                    n(0),
                    n(1),
                    &[n(2), n(3), n(4), n(5)],
                    (n(6) >= 0).then_some(n(6)),
                );
                same(
                    vec![f.turn.into(), f.est.into(), d.known.into(), d.state as i64, d.why as i64, d.goal.into()],
                    &v[7..],
                );
            }
            "f" => {
                let s = s.as_ref().unwrap();
                let mut duty = [0; 3];
                for k in [0, 5] {
                    duty = f.step(
                        &cal,
                        s,
                        &Counts { ia: n(k), ib: n(k + 1), ha: n(k + 2), hb: n(k + 3), supply: n(k + 4) },
                    );
                }
                let input = Input {
                    vm: n(10),
                    ua: n(11),
                    warm: n(12),
                    trip: n(13) != 0,
                    rods: [n(14), n(15), n(16), n(17)],
                    flip: n(18) != 0,
                };
                let o = d.step(&f, &cal, s, &input);
                f.take(&o);
                let mine = [duty[0], duty[1], duty[2]].map(i64::from).into_iter().chain([
                    f.est.into(),
                    f.turn.into(),
                    f.w.into(),
                    d.state as i64,
                    d.why as i64,
                    d.out.into(),
                    f.iqr.into(),
                    f.saved.unwrap_or(-1).into(),
                    d.goal.into(),
                ]); // fmt: skip
                same(mine.collect(), &v[19..]);
            }
            _ => panic!("line {i}: {l}"),
        }
    }
    assert!(looked > 2000);
    assert!(wrong.is_empty(), "{} of {looked}\n{}", wrong.len(), wrong[..wrong.len().min(5)].join("\n"));
}
