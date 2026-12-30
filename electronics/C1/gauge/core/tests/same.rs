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
    let (mut looked, mut faults, mut wrong) = (0, [0u16; 3], Vec::new());
    let mut same = |i: usize, what: &str, mine: Vec<i64>, table: Vec<i64>| {
        if mine != table {
            wrong.push(format!("line {i}: {what}\n  here  {mine:?}\n  table {table:?}"));
        }
    };
    for (i, l) in lines.enumerate() {
        let f: Vec<&str> = l.split(',').collect();
        let n = |k: usize| f[k].parse::<i64>().unwrap();
        match f[0] {
            "c" => {
                let ask = c.probe.ask();
                let mine = vec![ask.registers[0].into(), ask.registers[1].into(), i64::from(ask.rest)];
                same(i, "next conversion", mine, vec![n(3), n(4), n(5)]);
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
                let words = c.words();
                same(i, "registers", words.map(i64::from).to_vec(), (1..=WORDS).map(n).collect());
                same(i, "zero", c.probe.zero.to_vec(), (WORDS + 1..WORDS + 4).map(n).collect());
                faults.iter_mut().zip([9, 12, 13]).for_each(|(f, k)| *f |= words[k]);
                looked += 1;
            }
            // question of the real driver of the control program, and the answer that it has accepted
            "q" => {
                let mut out = [0; LONGEST];
                assert_eq!(frame(&mut c, &bytes(f[1]), &mut out), Then::Answer(f[2].len() / 2), "line {i}");
                let whole = |b: &[u8]| b.iter().map(|x| i64::from(*x)).collect();
                same(i, "answer", whole(&out[..f[2].len() / 2]), whole(&bytes(f[2])));
            }
            other => panic!("line {i}: {other}"),
        }
    }
    assert!(
        wrong.is_empty(),
        "{} differences, the first ten:\n{}",
        wrong.len(),
        wrong[..wrong.len().min(10)].join("\n")
    );
    assert!(looked > 50, "only {looked} looks at the registers");
    // open wire, too far and silent were in it, or the comparison would prove little
    assert_eq!(faults[0] & 0b111, 0b111);
    assert_eq!(faults[1] & 1, 1);
    assert_eq!(faults[2] & 1, 1);
}
