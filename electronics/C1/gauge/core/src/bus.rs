//! The card as a Modbus RTU device: functions 3 and 4 to read, 6 and 16 to write. Two registers together are one number, the high half first.

pub use c1_core::bus::{LONGEST, Then};
use sense::crc16;

use crate::{Card, MARK, PROGRAM, WORDS};

/// Has to be written to keep the constants.
pub const KEEP: u16 = MARK;
/// What the control program expects at 0x2000 for 115200 baud without parity.
const SPEED: u16 = 5;

/// Reasons to refuse, as the standard numbers them.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum No {
    Function = 1,
    Address = 2,
    Value = 3,
    /// The ball is not still, not free or too far from the kept zero.
    Now = 4,
}

fn between(v: i64, least: i64, most: i64) -> Result<i64, No> {
    if (least..=most).contains(&v) { Ok(v) } else { Err(No::Value) }
}

/// Takes one frame from the line and writes the answer into `out`.
pub fn frame(c: &mut Card, q: &[u8], out: &mut [u8; LONGEST]) -> Then {
    if q.len() < 8 || q.len() > LONGEST || crc16(&q[..q.len() - 2]).to_le_bytes() != q[q.len() - 2..] {
        return Then::Nothing;
    }
    if u16::from(q[0]) != c.fixed.address {
        return Then::Nothing;
    }
    out[..2].copy_from_slice(&q[..2]);
    let mut keep = false;
    let n = act(c, &q[1..q.len() - 2], out, &mut keep).unwrap_or_else(|no| {
        (out[1], out[2], keep) = (q[1] | 0x80, no as u8, false);
        3
    });
    let sum = crc16(&out[..n]).to_le_bytes();
    out[n..n + 2].copy_from_slice(&sum);
    if keep { Then::Keep(n + 2) } else { Then::Answer(n + 2) }
}

fn act(c: &mut Card, q: &[u8], out: &mut [u8; LONGEST], keep: &mut bool) -> Result<usize, No> {
    let word = |i: usize| u16::from_be_bytes([q[i], q[i + 1]]);
    let (at, n) = (word(1), word(3));
    match q[0] {
        3 | 4 if q.len() == 5 => {
            let n = between(n.into(), 1, 125)? as usize;
            out[2] = 2 * n as u8;
            let now = c.words(); // all registers of one answer belong to the same moment
            for i in 0..n {
                let w = read(c, &now, at.checked_add(i as u16).ok_or(No::Address)?).ok_or(No::Address)?;
                out[3 + 2 * i..5 + 2 * i].copy_from_slice(&w.to_be_bytes());
            }
            Ok(3 + 2 * n)
        }
        6 if q.len() == 5 => {
            write(c, at, &[n], keep)?;
            out[2..6].copy_from_slice(&q[1..5]);
            Ok(6)
        }
        16 if q.len() > 6 => {
            let k = between(n.into(), 1, 123)? as usize;
            if q.len() != 6 + 2 * k || usize::from(q[5]) != 2 * k {
                return Err(No::Value);
            }
            let mut w = [0u16; 123];
            w[..k].iter_mut().enumerate().for_each(|(i, w)| *w = word(6 + 2 * i));
            write(c, at, &w[..k], keep)?;
            out[2..6].copy_from_slice(&q[1..5]);
            Ok(6)
        }
        3 | 4 | 6 | 16 => Err(No::Value),
        _ => Err(No::Function),
    }
}

/// The numbers at 0x0600: nine slopes, three bends, three zeros. And how large each may be.
fn constant(c: &mut Card, i: usize) -> (&mut i32, i64) {
    let f = &mut c.fixed;
    match i {
        0..=8 => (&mut f.slope[i / 3][i % 3], 2_000_000),
        9..=11 => (&mut f.cubic[i - 9], 50_000_000),
        _ => (&mut f.zero[i - 12], 8_388_607),
    }
}

fn read(c: &mut Card, now: &[u16; WORDS], at: u16) -> Option<u16> {
    Some(match at {
        0x0000..=0x0015 => now[usize::from(at)],
        0x0600..=0x061D => {
            let i = usize::from(at - 0x600);
            let v = *constant(c, i / 2).0;
            (if i % 2 == 1 { v } else { v >> 16 }) as u16
        }
        0x061E => c.fixed.floor,
        0x2000 => SPEED,
        0x4000 => c.fixed.address,
        0x5000 => KEEP,
        0x8000 => PROGRAM,
        _ => return None,
    })
}

fn write(c: &mut Card, at: u16, w: &[u16], keep: &mut bool) -> Result<(), No> {
    let one = i64::from(w[0]);
    match (at, w.len()) {
        (0x0106, 1) => {
            between(one, 1, 1)?;
            if !c.probe.tare(&c.fixed) { Err(No::Now) } else { Ok(()) }
        }
        (0x0107, 1) => {
            between(one, 1, 1)?;
            if !c.probe.new_zero(&mut c.fixed) { Err(No::Now) } else { Ok(()) }
        }
        (0x0600..=0x061C, k) if at % 2 == 0 && k % 2 == 0 && usize::from(at - 0x600) + k <= 30 => {
            let first = usize::from(at - 0x600) / 2;
            let value = |i: usize| (u32::from(w[2 * i]) << 16 | u32::from(w[2 * i + 1])) as i32;
            // all or nothing
            for i in 0..k / 2 {
                let most = constant(c, first + i).1;
                between(value(i).into(), -most, most)?;
            }
            (0..k / 2).for_each(|i| *constant(c, first + i).0 = value(i));
            Ok(())
        }
        (0x061E, 1) => {
            c.fixed.floor = w[0];
            c.shake.floor = w[0];
            Ok(())
        }
        (0x2000, 1) => between(one, SPEED.into(), SPEED.into()).map(|_| ()),
        (0x4000, 1) => {
            c.fixed.address = between(one, 1, 247)? as u16;
            Ok(())
        }
        (0x5000, 1) => {
            between(one, KEEP.into(), KEEP.into())?;
            (c.fixed.known, *keep) = (true, true);
            Ok(())
        }
        (0x0106..=0x0107 | 0x0600..=0x061E | 0x2000 | 0x4000 | 0x5000, _) => Err(No::Value),
        _ => Err(No::Address),
    }
}
