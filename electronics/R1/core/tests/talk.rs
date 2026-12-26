//! Replays what the control program said to its modules, word for word. `../test_bus.py` recorded `talk.csv` from the real `design/Control/modbus.py`.

use r1_core::analog::FULL;
use r1_core::board::{Board, Sample};
use r1_core::bus::{Bus, LONGEST, Then};
use r1_core::setup::Setup;

fn hex(s: &str) -> Vec<u8> {
    (0..s.len()).step_by(2).map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap()).collect()
}

#[test]
fn the_control_program_hears_what_it_expects() {
    let text = include_str!("talk.csv");
    let mut lines = text.lines().skip(1);
    let first = lines.next().unwrap();
    let words: Vec<u16> =
        first.split(',').nth(2).unwrap().split(' ').map(|w| u16::from_str_radix(w, 16).unwrap()).collect();
    let mut b = Board::new(Setup::from_words(&words).unwrap());
    let mut bus = Bus::new();
    let mut s = Sample::NONE;
    s.vacuum = (4500 * FULL).div_ceil(2 * s.supply); // no vacuum
    for _ in 0..200 {
        b.tick(0, &s); // the means settle
    }
    let (mut now, mut frames, mut out) = (0u32, 0, [0u8; LONGEST]);
    for line in lines {
        let c: Vec<&str> = line.split(',').collect();
        let t: u32 = c[0].parse().unwrap();
        while now < t {
            b.tick(now, &s);
            now += 1;
        }
        match c[1] {
            "inputs" => s.inputs = u32::from_str_radix(c[2], 16).unwrap(),
            "millivolts" => {
                for (i, v) in c[2].split(' ').enumerate() {
                    // the voltage at the plug halves in the divider. Rounded up so that the way back gives the same whole number
                    s.analog[i] = (v.parse::<u32>().unwrap() * FULL).div_ceil(2 * s.supply);
                }
            }
            "drive" => assert_eq!(format!("{:04X}", b.drive(now).bridges), c[2], "{line}"),
            "current" => assert_eq!(b.drive(now).currents.map(|x| x.to_string()).join(" "), c[2], "{line}"),
            "ask" => {
                frames += 1;
                let n = match bus.frame(now, &mut b, &hex(c[2]), &mut out) {
                    Then::Nothing => 0,
                    Then::Answer(n) | Then::Keep(n) => n,
                };
                let got: String = out[..n].iter().map(|x| format!("{x:02x}")).collect();
                assert_eq!(got, c[3], "at {t} ms: {}", c[2]);
            }
            other => panic!("{other}"),
        }
    }
    assert!(frames > 100, "{frames}");
}

#[test]
fn a_new_board_takes_its_setup() {
    let mut b = Board::new(Setup::EMPTY);
    let (mut bus, mut out, mut kept) = (Bus::new(), [0u8; LONGEST], false);
    for line in include_str!("setup.csv").lines().skip(1) {
        let c: Vec<&str> = line.split(',').collect();
        let then = bus.frame(0, &mut b, &hex(c[1]), &mut out);
        let n = match then {
            Then::Nothing => 0,
            Then::Answer(n) | Then::Keep(n) => n,
        };
        assert_eq!(out[..n], hex(c[2]), "{}", c[1]);
        if let Then::Keep(_) = then {
            // the chip writes the words into its flash and starts again
            (b, kept) = (Board::new(Setup::from_words(bus.words()).unwrap()), true);
        }
    }
    assert!(kept && b.setup.modules.iter().flatten().count() == 4);
}
