//! The card on the line, and what the simulation in `../chain.py` does not reach.

use gauge_core::bus::{LONGEST, Then, frame};
use gauge_core::probe::{FAR, ROUNDS, place};
use gauge_core::shake::Talk;
use gauge_core::{Card, Constants, MARK, WORDS, probe, root, shake, wrist};
use sense::crc16;

fn question(b: &[u8]) -> Vec<u8> {
    let mut q = b.to_vec();
    q.extend(crc16(b).to_le_bytes());
    q
}

/// Sends a frame and gives the answer without address and check number.
fn ask(c: &mut Card, b: &[u8]) -> Option<(Vec<u8>, bool)> {
    let mut out = [0; LONGEST];
    let (n, keep) = match frame(c, &question(b), &mut out) {
        Then::Nothing => return None,
        Then::Answer(n) => (n, false),
        Then::Keep(n) => (n, true),
    };
    assert_eq!(crc16(&out[..n - 2]).to_le_bytes(), out[n - 2..n]);
    assert_eq!(out[0], b[0]);
    Some((out[1..n - 2].to_vec(), keep))
}

fn read(c: &mut Card, function: u8, at: u16, n: u16) -> Option<Vec<u16>> {
    let [a, b] = at.to_be_bytes();
    let (r, _) = ask(c, &[c.fixed.address as u8, function, a, b, 0, n as u8])?;
    if r[0] != function {
        return None;
    }
    assert_eq!(usize::from(r[1]), 2 * usize::from(n));
    Some(r[2..].chunks(2).map(|w| u16::from_be_bytes([w[0], w[1]])).collect())
}

/// Err: the number of the refusal.
fn write(c: &mut Card, at: u16, w: u16) -> Result<bool, u8> {
    let ([a, b], [d, e]) = (at.to_be_bytes(), w.to_be_bytes());
    let (r, keep) = ask(c, &[c.fixed.address as u8, 6, a, b, d, e]).unwrap();
    if r[0] == 6 { Ok(keep) } else { Err(r[1]) }
}

const REST: i32 = 5036 * 838; // one input while the current looks for a broken wire

/// Goes on for so many ms with these steps of the arms and a noise of a few steps.
fn run(c: &mut Card, now: &mut u32, ms: u32, arms: [i32; 3]) {
    let end = *now + ms;
    let mut k = 0;
    while *now < end {
        let a = c.probe.ask();
        k = (k * 31 + 7) % 101;
        let code = match a.registers[0] {
            0x2E => arms[0] + k,
            0x4E => arms[1] + k,
            0x5E => arms[2] + k,
            _ => REST,
        };
        *now += 2 + u32::from(a.rest) / 1000;
        c.converted(*now, code);
        c.tick(*now);
    }
}

fn known() -> Constants {
    Constants { known: true, ..Constants::default() }
}

#[test]
fn every_register_of_the_list_exists_and_no_other() {
    let mut c = Card::new(Some(known()));
    let mut listed = std::collections::HashSet::new();
    let mut lines = include_str!("../../registers.csv").lines();
    assert!(lines.next().unwrap().starts_with("register,words,name,unit,access,least,most,what"));
    for l in lines {
        let f: Vec<&str> = l.split(',').collect();
        let at = u16::from_str_radix(&f[0][2..], 16).unwrap();
        let n: u16 = f[1].parse().unwrap();
        listed.extend(at..at + n);
        if f[4].contains('R') {
            assert!(read(&mut c, 3, at, n).is_some(), "{l}");
            assert!(read(&mut c, 4, at, n).is_some(), "{l}");
        }
        if !f[4].contains('W') {
            assert_eq!(write(&mut c, at, 0), Err(2), "{l}");
        }
    }
    for at in 0..=0xFFFF {
        if !listed.contains(&at) {
            assert!(read(&mut c, 3, at, 1).is_none(), "{at:#x} is not in the list");
        }
    }
}

#[test]
fn what_the_control_program_asks_for() {
    let mut c = Card::new(None);
    let w = read(&mut c, 4, 0, 9).unwrap();
    assert_eq!((w[0], w[1]), (0x4942, 1));
    assert_eq!(w[2] & 7, 0, "nothing is sound before anything was measured");
    assert_eq!(read(&mut c, 3, 0x4000, 1).unwrap(), [3], "address on the line of the gauge cell");
    // not for this card, broken, or another function
    assert!(ask(&mut c, &[4, 4, 0, 0, 0, 9]).is_none());
    let mut out = [0; LONGEST];
    let mut q = question(&[3, 4, 0, 0, 0, 9]);
    q[3] ^= 1;
    assert_eq!(frame(&mut c, &q, &mut out), Then::Nothing);
    assert_eq!(ask(&mut c, &[3, 5, 0, 0, 0, 9]).unwrap().0, [0x85, 1]);
    assert_eq!(ask(&mut c, &[3, 4, 0, 0, 0, 126]).unwrap().0, [0x84, 3]);
}

#[test]
fn constants_are_written_whole_and_kept() {
    let mut c = Card::new(None);
    let v: Vec<i32> = (0..15).map(|i| i * 1111 - 7000).collect();
    let mut q = vec![3, 16, 6, 0, 0, 30, 60];
    v.iter().for_each(|v| q.extend(v.to_be_bytes()));
    assert_eq!(ask(&mut c, &q).unwrap().0, [16, 6, 0, 0, 30]);
    let got = read(&mut c, 3, 0x600, 30).unwrap();
    let got: Vec<i32> = got.chunks(2).map(|w| (i32::from(w[0]) << 16) | i32::from(w[1])).collect();
    assert_eq!(got, v);
    assert_eq!((c.fixed.slope[2][2], c.fixed.cubic[0], c.fixed.zero[2]), (v[8], v[9], v[14]));
    // half a number, one that is too large, and one register past the end
    let was = c.fixed;
    assert_eq!(write(&mut c, 0x600, 1), Err(3));
    assert_eq!(ask(&mut c, &[3, 16, 6, 0, 0, 4, 8, 0, 0, 0, 1, 0x7F, 0, 0, 0]).unwrap().0, [0x90, 3]);
    assert_eq!(ask(&mut c, &[3, 16, 6, 0x1C, 0, 4, 8, 0, 0, 0, 1, 0, 0, 0, 1]).unwrap().0, [0x90, 3]);
    assert_eq!(c.fixed, was);
    assert_eq!(write(&mut c, 0x5000, 1), Err(3));
    assert!(!c.fixed.known);
    assert_eq!(write(&mut c, 0x5000, MARK), Ok(true));
    assert!(c.fixed.known);
    assert_eq!(write(&mut c, 0x4000, 248), Err(3));
    assert_eq!(write(&mut c, 0x4000, 9), Ok(false));
    assert!(read(&mut c, 4, 0, 1).is_some());
}

#[test]
fn the_calculated_constants_are_those_of_the_table() {
    let d = Constants::default();
    let mine: Vec<i32> = d.slope.into_iter().flatten().chain(d.cubic).collect();
    let table: Vec<i32> = include_str!("../../constants.csv")
        .lines()
        .skip(1)
        .map(|l| l.split(',').nth(2).unwrap().parse().unwrap())
        .collect();
    assert_eq!(mine, table);
    assert!(!d.known);
}

#[test]
fn zero_is_taken_only_from_a_free_ball() {
    let mut c = Card::new(Some(known()));
    let mut now = 0;
    assert_eq!(write(&mut c, 0x106, 1), Err(4), "nothing measured yet");
    // the ball is held 0.1 mm down while the card starts: 100 um are about 132000 steps of each arm
    run(&mut c, &mut now, 1000, [132_000; 3]);
    assert_eq!(c.probe.faults(&c.fixed, now), probe::WANDERED | probe::NO_ZERO);
    assert_eq!(write(&mut c, 0x106, 1), Err(4));
    run(&mut c, &mut now, 1000, [1000; 3]);
    assert_eq!(c.probe.faults(&c.fixed, now), 0);
    assert!(c.probe.value.iter().all(|v| v.abs() < 500), "{:?}", c.probe.value);
    // a new probe has another zero: the person says so
    run(&mut c, &mut now, 1000, [300_000; 3]);
    assert_eq!(write(&mut c, 0x107, 1), Ok(false));
    assert!(c.fixed.zero.iter().all(|z| (z - 300_000).abs() < 200));
    assert_eq!(c.probe.faults(&c.fixed, now) & !probe::NO_ZERO, 0);
}

#[test]
fn too_far_stays_until_the_ball_is_back() {
    let mut c = Card::new(Some(known()));
    let mut now = 0;
    run(&mut c, &mut now, 1000, [0; 3]);
    run(&mut c, &mut now, 300, [1_100_000; 3]);
    let deep = c.probe.value[2].abs();
    assert!(deep > FAR[2], "{deep}");
    assert_eq!(c.probe.faults(&c.fixed, now), probe::TOO_FAR);
    run(&mut c, &mut now, 300, [500_000; 3]);
    assert_eq!(c.probe.faults(&c.fixed, now), probe::TOO_FAR, "still pushed");
    run(&mut c, &mut now, 300, [0; 3]);
    assert_eq!(c.probe.faults(&c.fixed, now), 0);
}

#[test]
fn a_touch_shows_after_two_rounds_and_one_wild_number_does_not() {
    let mut c = Card::new(Some(known()));
    let mut now = 0;
    run(&mut c, &mut now, 1000, [0; 3]);
    let before = now;
    while c.probe.value[2].abs() < 90_000 {
        run(&mut c, &mut now, 1, [132_000; 3]);
        assert!(now - before < 40, "{} ms", now - before);
    }
    run(&mut c, &mut now, 1000, [0; 3]);
    let whole = c.probe.n;
    assert_eq!(whole, ROUNDS);
    while c.probe.ask().registers[0] != 0x4E {
        run(&mut c, &mut now, 1, [0; 3]);
    }
    c.converted(now, 400_000);
    run(&mut c, &mut now, 50, [0; 3]);
    assert_eq!(c.probe.n, ROUNDS);
    assert!(c.probe.value.iter().all(|v| v.abs() < 500), "{:?}", c.probe.value);
}

#[test]
fn no_number_runs_over() {
    let mut c = Constants { slope: [[2_000_000, -2_000_000, 2_000_000]; 3], cubic: [50_000_000; 3], ..known() };
    for sign in [1, -1] {
        c.cubic = [sign * 50_000_000; 3];
        for a in [i64::from(i32::MIN), -(1 << 23), 0, (1 << 23) - 1, i64::from(i32::MAX)] {
            place(&c, [a << 8, -a << 8, a << 8], [-a << 8, a << 8, 0]);
        }
    }
    let mut s = shake::Shake::new(0);
    for i in 0..300u32 {
        let d = if i % 2 == 0 { [0x7F, 0xFF, 0xF0].repeat(3) } else { [0x80, 0, 0].repeat(3) };
        let answer = |t: Talk| match t {
            Talk::Write(..) => vec![],
            Talk::Read(_, 3) => vec![0xAD, 0x1D, 0xED],
            Talk::Read(..) => [vec![1, 0, 0, 0], d.clone()].concat(),
        };
        let now = i * 20;
        let t = s.next(now).unwrap();
        s.answer(now, Some(&answer(t)));
    }
    assert_eq!(s.shown(), 32_767);
}

#[test]
fn roots() {
    for v in (0..2000u64).chain([u64::from(u32::MAX), 1 << 40, (1 << 40) - 1, u64::MAX]) {
        let r = u128::from(root(v));
        assert!(r * r <= v.into() && (r + 1) * (r + 1) > v.into(), "{v}");
    }
}

#[test]
fn the_clock_may_run_over() {
    let mut s = shake::Shake::new(0);
    s.answer(u32::MAX - 100, None); // again in half a second, on the other side of zero
    assert_eq!(s.next(u32::MAX), None);
    assert_eq!(s.next(398), None);
    assert!(matches!(s.next(399), Some(Talk::Write(0x2F, _))));
    let mut w = wrist::Wrist::default();
    (0..64).for_each(|_| w.pulse(u32::MAX, 32_000, 16_000));
    assert_eq!(w.faults(5), 0);
    assert_eq!(w.faults(40), wrist::SILENT);
    assert_eq!(w.angle, 17_960); // 16000 x 4119 / 32000 less 16 parts of 4096
}

#[test]
fn registers_fit_into_one_question() {
    let mut c = Card::new(Some(known()));
    assert_eq!(read(&mut c, 4, 0, WORDS as u16).unwrap(), c.words());
}
