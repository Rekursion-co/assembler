//! The program and its twin `../program.py` have to agree on every number. `../chain.py` writes same.txt while it simulates a card with a touch from the side,
//! a wild number, a broken wire, a push too far and silent sensors.

use gauge_core::bus::{LONGEST, Then, frame};
use gauge_core::{Card, Constants, WORDS, shake::Talk};

fn bytes(hex: &str) -> Vec<u8> {
    (0..hex.len() / 2).map(|i| u8::from_str_radix(&hex[2 * i..2 * i + 2], 16).unwrap()).collect()
}

#[test]
fn the_same_numbers_as_the_simulation() {
    let mut lines = include_str!("same.txt").lines();
    let v: Vec<i32> = lines.next().unwrap().split(',').skip(1).map(|x| x.parse().unwrap()).collect();
    let fixed = Constants {
        slope: std::array::from_fn(|a| std::array::from_fn(|k| v[3 * a + k])),
        cubic: [v[9], v[10], v[11]],
        zero: [v[12], v[13], v[14]],
        floor: v[15] as u16,
        address: 3,
        known: true,
    };
    let mut c = Card::new(Some(fixed));
    let (mut looked, mut faults) = (0, [0u16; 3]);
    for (i, l) in lines.enumerate() {
        let f: Vec<&str> = l.split(',').collect();
        let n = |k: usize| f[k].parse::<i64>().unwrap();
        match f[0] {
            "c" => {
                let ask = c.probe.ask();
                let mine = [ask.registers[0].into(), ask.registers[1].into(), i64::from(ask.rest)];
                assert_eq!(mine, [n(3), n(4), n(5)], "line {i}");
                c.converted(n(1) as u32, n(2) as i32);
            }
            "a" => {
                let now = n(1) as u32;
                let asked = c.shake.next(now).unwrap_or_else(|| panic!("line {i}: nothing to ask"));
                let data = f[2].strip_prefix('x').map(bytes);
                if let (Talk::Read(_, n), Some(d)) = (asked, &data) {
                    assert_eq!(d.len(), n, "line {i}");
                }
                c.shake.answer(now, data.as_deref());
            }
            "p" => c.wrist.pulse(n(1) as u32, n(2) as u32, n(3) as u32),
            "t" => c.tick(n(1) as u32),
            "w" => {
                let want: Vec<u16> = (1..=WORDS).map(|k| n(k) as u16).collect();
                assert_eq!(c.words().to_vec(), want, "line {i}: registers");
                assert_eq!(c.probe.zero.to_vec(), (WORDS + 1..WORDS + 4).map(n).collect::<Vec<_>>(), "line {i}: zero");
                faults.iter_mut().zip([9, 12, 13]).for_each(|(f, k)| *f |= want[k]);
                looked += 1;
            }
            // question of the real driver of the control program, and the answer that it has accepted
            "q" => {
                let mut out = [0; LONGEST];
                assert_eq!(frame(&mut c, &bytes(f[1]), &mut out), Then::Answer(f[2].len() / 2), "line {i}");
                assert_eq!(out[..f[2].len() / 2], bytes(f[2]), "line {i}: answer");
            }
            other => panic!("line {i}: {other}"),
        }
    }
    assert!(looked > 50, "only {looked} looks at the registers");
    // open wire, too far and silent were in it, or the comparison would prove little
    assert_eq!(faults[0] & 0b111, 0b111);
    assert_eq!(faults[1] & 1, 1);
    assert_eq!(faults[2] & 1, 1);
}
