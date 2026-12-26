//! Modbus RTU as the bought modules speak it: IO 8CH, Relay (D), Analog Input 8CH and Analog Output 8CH of Waveshare. The numbers of the registers are those that `design/Control/modbus.py` uses.
//!
//! Registers that only R1 has, at the address of any of its modules:
//!
//! | Register | What |
//! |---|---|
//! | 0x5000 | write 0x5253: check the new setup and keep it. Read: 0x5231, "R1" |
//! | 0x5001 | time without a call until dangerous outputs go off, in 0.1 s. For all modules of the board |
//! | 0x5002 | outputs of this module that go off then, one bit each |
//! | 0x5010 to 0x5014 | 24 V that stays on, 24 V that a stop cuts, 12 V, all in mV. Times that dangerous outputs were switched off. Modules on this board |
//! | 0x5100 on | words of a new setup, see [`crate::setup`] |
//!
//! A change of 0x5001 or 0x5002 is lost when the power goes off. The setup in the chip stays.

use crate::board::Board;
use crate::setup::{Kind, Setup, WORDS};
use crate::{CHANNELS, MODULES};

/// Address of a board that has no setup yet.
pub const FRESH: u8 = 247;
/// Longest frame.
pub const LONGEST: usize = 256;
/// Version that all modules of R1 report, in hundredths.
pub const VERSION: u16 = 100;
const KEEP: u16 = 0x5253;

pub fn crc(b: &[u8]) -> u16 {
    let mut c = 0xFFFFu16;
    for x in b {
        c ^= u16::from(*x);
        for _ in 0..8 {
            c = if c & 1 == 1 { c >> 1 ^ 0xA001 } else { c >> 1 };
        }
    }
    c
}

/// What the chip has to do after a frame.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Then {
    /// Not for this board, or broken: stay silent.
    Nothing,
    /// Send so many bytes.
    Answer(usize),
    /// Send them, then write the new setup into the flash and start again.
    Keep(usize),
}

/// Reasons to refuse, as the standard numbers them.
enum No {
    Function = 1,
    Address = 2,
    Value = 3,
}

pub struct Bus {
    fresh: [u16; WORDS],
}

struct Writer<'a> {
    out: &'a mut [u8; LONGEST],
    n: usize,
}

impl Writer<'_> {
    fn put(&mut self, b: &[u8]) {
        for x in b {
            if self.n < LONGEST {
                self.out[self.n] = *x;
                self.n += 1;
            }
        }
    }
}

fn word(b: &[u8], i: usize) -> u16 {
    u16::from_be_bytes([b[i], b[i + 1]])
}

impl Default for Bus {
    fn default() -> Self {
        Self::new()
    }
}

impl Bus {
    pub const fn new() -> Bus {
        Bus { fresh: [0; WORDS] }
    }

    /// The words that wait to be kept.
    pub fn words(&self) -> &[u16; WORDS] {
        &self.fresh
    }

    /// Takes one frame from the line and writes the answer into `out`.
    pub fn frame(&mut self, now: u32, b: &mut Board, q: &[u8], out: &mut [u8; LONGEST]) -> Then {
        if q.len() < 4 || q.len() > LONGEST || crc(&q[..q.len() - 2]).to_le_bytes() != q[q.len() - 2..] {
            return Then::Nothing;
        }
        let me = (0..MODULES).find(|i| b.setup.modules[*i].is_some_and(|m| m.address == q[0]));
        let empty = b.setup.modules.iter().all(Option::is_none);
        if me.is_none() && !(empty && q[0] == FRESH) {
            return Then::Nothing;
        }
        if let Some(i) = me {
            b.state[i].heard = now;
        }
        let mut w = Writer { out, n: 0 };
        w.put(&q[..2]);
        let mut keep = false;
        if let Err(no) = self.act(now, b, me, q[1], &q[2..q.len() - 2], &mut w, &mut keep) {
            w.n = 0;
            w.put(&[q[0], q[1] | 0x80, no as u8]);
        }
        let c = crc(&w.out[..w.n]).to_le_bytes();
        w.put(&c);
        if keep { Then::Keep(w.n) } else { Then::Answer(w.n) }
    }

    #[allow(clippy::too_many_arguments)]
    fn act(
        &mut self,
        now: u32,
        b: &mut Board,
        me: Option<usize>,
        function: u8,
        d: &[u8],
        w: &mut Writer,
        keep: &mut bool,
    ) -> Result<(), No> {
        if d.len() < 4 {
            return Err(No::Value);
        }
        let (at, v) = (word(d, 0), word(d, 2));
        let switches = me.filter(|i| b.setup.modules[*i].is_some_and(|m| m.kind.switches()));
        match function {
            1 | 2 => {
                let i = switches.ok_or(No::Function)?;
                if v == 0 || usize::from(at) + usize::from(v) > CHANNELS {
                    return Err(No::Address);
                }
                let mut bits = 0u8;
                for c in 0..usize::from(v) {
                    let c0 = usize::from(at) + c;
                    let on = if function == 1 { b.state[i].coils >> c0 & 1 == 1 } else { b.input(i, c0) };
                    bits |= u8::from(on) << c;
                }
                w.put(&[1, bits]);
            }
            3 | 4 => {
                if v == 0 || v > 125 {
                    return Err(No::Value);
                }
                w.put(&[(2 * v) as u8]);
                for k in 0..v {
                    let x = self.read(b, me, function, at.checked_add(k).ok_or(No::Address)?).ok_or(No::Address)?;
                    w.put(&x.to_be_bytes());
                }
            }
            5 => {
                let i = switches.ok_or(No::Function)?;
                coil(now, b, i, at, v)?;
                w.put(&d[..4]);
            }
            6 => {
                self.write(b, me, at, v, keep)?;
                w.put(&d[..4]);
            }
            15 => {
                let i = switches.ok_or(No::Function)?;
                let n = usize::from(v);
                if n == 0 || d.len() != 5 + n.div_ceil(8) || usize::from(d[4]) != n.div_ceil(8) {
                    return Err(No::Value);
                }
                if usize::from(at) + n > CHANNELS {
                    return Err(No::Address);
                }
                for c in 0..n {
                    let on = d[5 + c / 8] >> (c % 8) & 1 == 1;
                    set(b, i, usize::from(at) + c, on, None);
                }
                w.put(&d[..4]);
            }
            16 => {
                if v == 0 || v > 123 || d.len() != 5 + 2 * usize::from(v) || usize::from(d[4]) != 2 * usize::from(v) {
                    return Err(No::Value);
                }
                for k in 0..v {
                    // all addresses first, so that a refused frame changes nothing
                    self.may(b, me, at.checked_add(k).ok_or(No::Address)?, word(d, 5 + 2 * usize::from(k)))?;
                }
                for k in 0..v {
                    self.write(b, me, at + k, word(d, 5 + 2 * usize::from(k)), keep)?;
                }
                w.put(&d[..4]);
            }
            _ => return Err(No::Function),
        }
        Ok(())
    }

    fn read(&self, b: &Board, me: Option<usize>, function: u8, at: u16) -> Option<u16> {
        let i = me?;
        let m = b.setup.modules[i]?;
        let s = &b.state[i];
        let c = usize::from(at & 7);
        match at {
            0..=7 if m.kind == Kind::Ai8 && function == 4 => Some(b.value(i, c)),
            0..=7 if m.kind == Kind::Ao8 && function == 3 => Some(s.currents[c]),
            0x1000..=0x1007 if m.kind == Kind::Ai8 && function == 3 => Some(s.range[c]),
            _ if function != 3 => None,
            0x2000 => Some(5), // 115200 baud without parity, nothing else
            0x4000 => Some(u16::from(m.address)),
            0x5000 => Some(crate::setup::MARK),
            0x5001 => Some((b.silence_ms / 100) as u16),
            0x5002 => Some(u16::from(s.watched)),
            0x5010..=0x5012 => Some(b.feeds[usize::from(at - 0x5010)].min(65535) as u16),
            0x5013 => Some(b.silences),
            0x5014 => Some(b.setup.modules.iter().flatten().count() as u16),
            0x8000 => Some(VERSION),
            _ => None,
        }
    }

    fn may(&self, b: &Board, me: Option<usize>, at: u16, v: u16) -> Result<(), No> {
        if (0x5100..0x5100 + WORDS as u16).contains(&at) {
            return Ok(());
        }
        if at == 0x5000 {
            return if v == KEEP && Setup::from_words(&self.fresh).is_ok() { Ok(()) } else { Err(No::Value) };
        }
        let m = me.and_then(|i| b.setup.modules[i]).ok_or(No::Address)?;
        let fine = match at {
            0..=7 if m.kind == Kind::Ao8 => v <= 20_000,
            0x1000..=0x1007 if m.kind == Kind::Ai8 => v <= 3,
            0x5001 => (5..=255).contains(&v),
            0x5002 => m.kind.switches() && v <= 255,
            _ => return Err(No::Address),
        };
        if fine { Ok(()) } else { Err(No::Value) }
    }

    fn write(&mut self, b: &mut Board, me: Option<usize>, at: u16, v: u16, keep: &mut bool) -> Result<(), No> {
        self.may(b, me, at, v)?;
        let c = usize::from(at & 7);
        match (at, me) {
            (0..=7, Some(i)) => b.state[i].currents[c] = v,
            (0x1000..=0x1007, Some(i)) => b.state[i].range[c] = v,
            (0x5000, _) => *keep = true,
            (0x5001, _) => b.silence_ms = u32::from(v) * 100,
            (0x5002, Some(i)) => b.state[i].watched = v as u8,
            (0x5100.., _) => self.fresh[usize::from(at - 0x5100)] = v,
            _ => return Err(No::Address),
        }
        Ok(())
    }
}

fn set(b: &mut Board, i: usize, c: usize, on: bool, until: Option<u32>) {
    let s = &mut b.state[i];
    s.coils = s.coils & !(1 << c) | u8::from(on) << c;
    s.until[c] = until;
}

/// Function 5: one output on, off, turned over, or on for a while.
fn coil(now: u32, b: &mut Board, i: usize, at: u16, v: u16) -> Result<(), No> {
    match at {
        0..=7 | 0xFF => {
            for c in if at == 0xFF { 0..CHANNELS } else { usize::from(at)..usize::from(at) + 1 } {
                let on = match v {
                    0xFF00 => true,
                    0 => false,
                    0x5500 => b.state[i].coils >> c & 1 == 0,
                    _ => return Err(No::Value),
                };
                set(b, i, c, on, None);
            }
            Ok(())
        }
        0x200..=0x207 => {
            // on for v x 0.1 s. A new call sets the time anew
            if v == 0 || v > 0x7FFF {
                return Err(No::Value);
            }
            set(b, i, usize::from(at - 0x200), true, Some(now.wrapping_add(u32::from(v) * 100)));
            Ok(())
        }
        _ => Err(No::Address),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::board::Sample;

    fn board() -> Board {
        // DIO8 at 3: outputs S1A, S1B, L1 ahead, L1 back. The first and the third are dangerous. RL8 at 4: L2A. AI8 at 5, AO8 at 6
        let mut w = [0u16; 42];
        w[0] = 0x5231;
        w[1] = 30 << 8 | 4;
        w[2] = 0x0103;
        w[3] = 0x1001;
        w[4] = 0x1102;
        w[5] = 0x2403;
        w[6] = 0x3404;
        w[11] = 0b0101;
        w[12] = 0x0204;
        w[13] = 0x1A05;
        w[22] = 0x0305;
        w[23] = 0x0001;
        w[24] = 0x0002;
        w[25] = 0x0040;
        w[32] = 0x0406;
        w[33] = 0x4100;
        Board::new(Setup::from_words(&w).unwrap())
    }

    fn ask(bus: &mut Bus, b: &mut Board, now: u32, q: &[u8]) -> Vec<u8> {
        let mut f = q.to_vec();
        f.extend(crc(q).to_le_bytes());
        let mut out = [0; LONGEST];
        match bus.frame(now, b, &f, &mut out) {
            Then::Nothing => vec![],
            Then::Answer(n) | Then::Keep(n) => {
                assert_eq!(crc(&out[..n - 2]).to_le_bytes(), out[n - 2..n]);
                out[..n - 2].to_vec()
            }
        }
    }

    #[test]
    fn known_check_sum() {
        assert_eq!(crc(&[1, 3, 0, 0, 0, 1]).to_le_bytes(), [0x84, 0x0A]); // example of the standard
    }

    #[test]
    fn silent_to_others_and_to_broken_frames() {
        let (mut bus, mut b) = (Bus::new(), board());
        assert!(ask(&mut bus, &mut b, 0, &[9, 2, 0, 0, 0, 8]).is_empty());
        let mut out = [0; LONGEST];
        assert_eq!(bus.frame(0, &mut b, &[3, 2, 0, 0, 0, 8, 1, 2], &mut out), Then::Nothing);
        assert!(
            ask(&mut bus, &mut b, 0, &[247, 3, 0x40, 0, 0, 1]).is_empty(),
            "a board with a setup does not listen to 247"
        );
    }

    #[test]
    fn refuses_what_a_module_does_not_have() {
        let (mut bus, mut b) = (Bus::new(), board());
        assert_eq!(ask(&mut bus, &mut b, 0, &[5, 5, 0, 0, 0xFF, 0]), [5, 0x85, 1]);
        assert_eq!(ask(&mut bus, &mut b, 0, &[3, 2, 0, 4, 0, 8]), [3, 0x82, 2]);
        assert_eq!(ask(&mut bus, &mut b, 0, &[6, 6, 0, 0, 0x4E, 0x21]), [6, 0x86, 3]); // 20001 uA
        assert_eq!(ask(&mut bus, &mut b, 0, &[6, 16, 0, 7, 0, 2, 4, 0, 1, 0, 1]), [6, 0x90, 2]);
        assert_eq!(b.state[3].currents, [0; 8], "a refused frame changes nothing");
    }

    #[test]
    fn dangerous_outputs_go_off_when_nobody_calls() {
        let (mut bus, mut b) = (Bus::new(), board());
        for c in 0..4u8 {
            ask(&mut bus, &mut b, 0, &[3, 5, 0, c, 0xFF, 0]);
        }
        ask(&mut bus, &mut b, 0, &[4, 5, 0, 0, 0xFF, 0]);
        for t in 0..2999 {
            b.tick(t, &Sample::NONE);
        }
        assert_eq!((b.state[0].coils, b.state[1].coils), (0b1111, 1));
        for t in 2999..3002 {
            b.tick(t, &Sample::NONE);
        }
        assert_eq!((b.state[0].coils, b.state[1].coils), (0b1010, 1), "a valve that holds a part stays as it is");
        assert_eq!(b.silences, 1);
        // a call keeps them on
        ask(&mut bus, &mut b, 4000, &[3, 5, 0, 0, 0xFF, 0]);
        for t in 4000..12_000 {
            if t % 1000 == 0 {
                ask(&mut bus, &mut b, t, &[3, 2, 0, 0, 0, 8]);
            }
            b.tick(t, &Sample::NONE);
        }
        assert_eq!(b.state[0].coils & 1, 1);
    }

    #[test]
    fn on_for_a_while_and_again() {
        let (mut bus, mut b) = (Bus::new(), board());
        let mut last = 0;
        for t in 0..20_000 {
            if t <= 10_000 && t % 1000 == 0 {
                ask(&mut bus, &mut b, t, &[3, 5, 2, 0, 0, 30]);
            }
            b.tick(t, &Sample::NONE);
            if b.state[0].coils & 1 == 1 {
                last = t;
            }
        }
        assert_eq!(last, 12_999, "3 s after the last call");
    }

    #[test]
    fn time_starts_again_from_zero() {
        let (mut bus, mut b) = (Bus::new(), board());
        let start = u32::MAX - 500;
        ask(&mut bus, &mut b, start, &[3, 5, 2, 0, 0, 10]);
        for k in 0..999 {
            b.tick(start.wrapping_add(k), &Sample::NONE);
        }
        assert_eq!(b.state[0].coils, 1);
        b.tick(start.wrapping_add(1000), &Sample::NONE);
        assert_eq!(b.state[0].coils, 0);
    }

    #[test]
    fn a_motor_rests_before_it_turns_around() {
        let (mut bus, mut b) = (Bus::new(), board());
        ask(&mut bus, &mut b, 0, &[3, 5, 0, 2, 0xFF, 0]);
        assert_eq!(b.drive(0).bridges, 1 << 8);
        ask(&mut bus, &mut b, 10, &[3, 5, 0, 3, 0xFF, 0]);
        assert_eq!(b.drive(10).bridges, 0, "up and down at once: neither");
        ask(&mut bus, &mut b, 20, &[3, 5, 0, 2, 0, 0]);
        assert_eq!(b.drive(50).bridges, 0);
        assert_eq!(b.drive(100).bridges, 2 << 8);
    }

    #[test]
    fn two_switches_on_one_bridge() {
        let (mut bus, mut b) = (Bus::new(), board());
        ask(&mut bus, &mut b, 0, &[3, 5, 0, 0, 0xFF, 0]);
        assert_eq!(b.drive(0).bridges, 2, "A to 0 V, B to plus");
        ask(&mut bus, &mut b, 0, &[3, 5, 0, 1, 0xFF, 0]);
        assert_eq!(b.drive(0).bridges, 3, "both to 0 V");
        ask(&mut bus, &mut b, 0, &[3, 15, 0, 0, 0, 8, 1, 0]);
        assert_eq!(b.drive(0).bridges, 0);
    }

    #[test]
    fn a_pin_with_24_volts_loses_its_shunt() {
        let (mut bus, mut b) = (Bus::new(), board());
        ask(&mut bus, &mut b, 0, &[5, 16, 0x10, 0, 0, 2, 4, 0, 3, 0, 0]);
        assert_eq!(b.drive(0).shunts, 1);
        let mut s = Sample::NONE;
        s.analog[0] = crate::analog::FULL * 1200 / 6600; // 1.2 V over the shunt
        for t in 0..100 {
            b.tick(t, &s);
        }
        let v = ask(&mut bus, &mut b, 100, &[5, 4, 0, 0, 0, 1]);
        assert!(u16::from_be_bytes([v[3], v[4]]).abs_diff(12_006) < 12, "{v:?}");
        s.analog[0] = crate::analog::FULL;
        b.tick(100, &s);
        assert_eq!(b.drive(100).shunts, 0, "after one reading");
        s.analog[0] = 0;
        for t in 101..1100 {
            b.tick(t, &s);
        }
        assert_eq!(b.drive(1099).shunts, 0);
        b.tick(1100, &s);
        assert_eq!(b.drive(1100).shunts, 1, "tried again after a second");
    }

    #[test]
    fn a_fresh_board_takes_its_setup() {
        let (mut bus, mut b) = (Bus::new(), Board::new(Setup::EMPTY));
        assert_eq!(ask(&mut bus, &mut b, 0, &[247, 6, 0x50, 0, 0x52, 0x53]), [247, 0x86, 3], "nothing to keep yet");
        let words = [0x5231u16, 30 << 8 | 1, 0x0111, 1, 0, 0, 0, 0, 0, 0, 0, 0];
        for (i, w) in words.iter().enumerate() {
            let [a, c] = w.to_be_bytes();
            assert_eq!(ask(&mut bus, &mut b, 0, &[247, 6, 0x51, i as u8, a, c]).len(), 6);
        }
        let mut out = [0; LONGEST];
        let mut q = vec![247, 6, 0x50, 0, 0x52, 0x53];
        q.extend(crc(&q).to_le_bytes());
        assert_eq!(bus.frame(0, &mut b, &q, &mut out), Then::Keep(8));
        assert_eq!(Setup::from_words(bus.words()).unwrap().modules[0].unwrap().address, 0x11);
    }

    #[test]
    fn any_rubbish_is_survived() {
        let (mut bus, mut b) = (Bus::new(), board());
        let mut x = 12345u32;
        let mut out = [0; LONGEST];
        for t in 0..200_000u32 {
            let mut q = [0u8; 20];
            for v in &mut q {
                x = x.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                *v = (x >> 24) as u8;
            }
            q[0] = 3 + (q[0] & 3);
            q[1] = [1, 2, 3, 4, 5, 6, 15, 16][usize::from(q[1] & 7)];
            let n = 4 + usize::from(q[19]) % 14;
            let c = crc(&q[..n]).to_le_bytes();
            q[n] = c[0];
            q[n + 1] = c[1];
            assert_ne!(bus.frame(t, &mut b, &q[..n + 2], &mut out), Then::Nothing);
            b.tick(t, &Sample::NONE);
            b.drive(t);
        }
    }
}
