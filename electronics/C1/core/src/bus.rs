//! C1 as a Modbus RTU device: functions 3 and 4 to read, 6 and 16 to write. Two registers together are one number, the high half first.

use sense::{Frame, POINTS, crc16};

use crate::VERSION;
use crate::card::Card;
use crate::job::Point;

/// Address of a card that has none yet.
pub const FRESH: u16 = 247;
/// Longest frame.
pub const LONGEST: usize = 256;
/// "C1", and what has to be written to keep the constants.
pub const KEEP: u16 = 0x4331;

/// What the chip has to do after a frame.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Then {
    /// Not for this card, or broken: stay silent.
    Nothing,
    /// Send so many bytes.
    Answer(usize),
    /// Send them, then write the constants into the flash.
    Keep(usize),
}

/// Reasons to refuse, as the standard numbers them.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum No {
    Function = 1,
    Address = 2,
    Value = 3,
}

/// What the program wants to send as a free frame.
#[derive(Clone, Copy, Debug)]
pub struct Bus {
    send: [u16; 20],
    count: u16,
}

impl Default for Bus {
    fn default() -> Self {
        Bus { send: [0; 20], count: 1 }
    }
}

fn half(v: i32, second: bool) -> u16 {
    (if second { v } else { v >> 16 }) as u16
}

fn set(v: &mut i32, second: bool, w: u16) {
    *v = if second { *v & !0xFFFF | i32::from(w) } else { *v & 0xFFFF | i32::from(w) << 16 };
}

fn between(w: u16, least: u16, most: u16) -> Result<u16, No> {
    if (least..=most).contains(&w) { Ok(w) } else { Err(No::Value) }
}

impl Bus {
    /// Takes one frame from the line and writes the answer into `out`.
    pub fn frame(&mut self, c: &mut Card, q: &[u8], out: &mut [u8; LONGEST]) -> Then {
        if q.len() < 8 || q.len() > LONGEST || crc16(&q[..q.len() - 2]).to_le_bytes() != q[q.len() - 2..] {
            return Then::Nothing;
        }
        if u16::from(q[0]) != c.fixed.address {
            return Then::Nothing;
        }
        out[..2].copy_from_slice(&q[..2]);
        let mut keep = false;
        let mut n = match self.act(c, &q[1..q.len() - 2], out, &mut keep) {
            Ok(n) => n,
            Err(no) => {
                (out[1], out[2], keep) = (q[1] | 0x80, no as u8, false);
                3
            }
        };
        let sum = crc16(&out[..n]).to_le_bytes();
        out[n..n + 2].copy_from_slice(&sum);
        n += 2;
        if keep { Then::Keep(n) } else { Then::Answer(n) }
    }

    fn act(&mut self, c: &mut Card, q: &[u8], out: &mut [u8; LONGEST], keep: &mut bool) -> Result<usize, No> {
        let word = |i: usize| u16::from_be_bytes([q[i], q[i + 1]]);
        let (at, n) = (word(1), word(3));
        match q[0] {
            3 | 4 if q.len() == 5 => {
                let n = usize::from(between(n, 1, 125)?);
                out[2] = 2 * n as u8;
                for i in 0..n {
                    let w = self.read(c, at.checked_add(i as u16).ok_or(No::Address)?).ok_or(No::Address)?;
                    out[3 + 2 * i..5 + 2 * i].copy_from_slice(&w.to_be_bytes());
                }
                Ok(3 + 2 * n)
            }
            6 if q.len() == 5 => {
                self.write(c, at, &[n], keep)?;
                out[2..6].copy_from_slice(&q[1..5]);
                Ok(6)
            }
            16 if q.len() > 6 => {
                let k = usize::from(between(n, 1, 123)?);
                if q.len() != 6 + 2 * k || usize::from(q[5]) != 2 * k {
                    return Err(No::Value);
                }
                let mut w = [0u16; 123];
                w[..k].iter_mut().enumerate().for_each(|(i, w)| *w = word(6 + 2 * i));
                self.write(c, at, &w[..k], keep)?;
                out[2..6].copy_from_slice(&q[1..5]);
                Ok(6)
            }
            3 | 4 | 6 | 16 => Err(No::Value),
            _ => Err(No::Function),
        }
    }

    fn read(&self, c: &Card, at: u16) -> Option<u16> {
        let j = &c.job;
        // two registers: the second one has an odd or an even place, whatever its first one has
        let two = |first: u16, v: i32| half(v, at != first);
        Some(match at {
            0x00..=0x01 => two(0x00, c.place()),
            0x02..=0x03 => two(0x02, c.index.unwrap_or(0)),
            0x04..=0x05 => two(0x04, c.force_now()),
            0x06..=0x07 => two(0x06, c.bridge[0]),
            0x08..=0x09 => two(0x08, c.bridge[1]),
            0x0A..=0x0B => two(0x0A, c.out),
            0x0C..=0x0D => two(0x0C, c.ring),
            0x0E => c.seen.nest.min(65535) as u16,
            0x0F => c.shunt.clamp(0, 65535) as u16,
            0x10 => c.inputs(),
            0x11 => c.seen.warm as u16,
            0x12 => c.seen.feed.min(65535) as u16,
            0x13 => c.faults(),
            0x14 => c.force_spread.clamp(0, 65535) as u16,
            0x15 => c.readings,
            0x16..=0x1F => 0,
            0x20..=0x21 => two(0x20, c.rise_at),
            0x22..=0x23 => two(0x22, c.fall_at),
            0x24 => c.edges,
            0x100 => c.want.nest,
            0x101 => u16::from(c.want.output),
            0x102 => c.want.cell as u16 + 1,
            0x103 => c.time,
            0x104..=0x105 => two(0x104, c.place()),
            0x106 => 0,
            0x200 => j.number,
            0x201 => j.state,
            0x202 => j.why,
            0x203 => j.index,
            0x204..=0x205 => two(0x204, j.given.0),
            0x206..=0x207 => two(0x206, j.given.1),
            0x208 => j.source,
            0x209 => j.points,
            0x20A => j.means,
            0x210 => u16::from(j.who.0),
            0x211 => u16::from(j.who.1),
            0x212 => j.who.2,
            0x213..=0x218 => {
                let i = 2 * usize::from(at - 0x213);
                u16::from_be_bytes([j.who.3[i], j.who.3[i + 1]])
            }
            0x220..=0x221 => two(0x220, j.raw),
            0x222 => j.raw_spread,
            0x223 => j.raw_warm as u16,
            0x224..=0x225 => two(0x224, j.paired),
            0x226..=0x227 => two(0x226, j.value),
            0x228 => u16::from(j.switched),
            0x20B..=0x20F | 0x219..=0x21F | 0x229 => 0,
            0x22A..=0x22B => two(0x22A, j.error),
            0x22C..=0x22D => two(0x22C, j.out),
            0x22E..=0x22F => two(0x22E, j.ring),
            0x300..=0x3FF => {
                let (i, k) = (usize::from(at - 0x300) / 8, (at - 0x300) % 8);
                let p = &j.table[i];
                match k {
                    0 | 1 => half(p.raw, k == 1),
                    2 | 3 => half(p.value, k == 3),
                    4 => p.spread,
                    5 => p.warm as u16,
                    6 => p.out,
                    _ => u16::from(p.taken),
                }
            }
            0x500 => self.count,
            0x501..=0x514 => self.send[usize::from(at - 0x501)],
            // the answer without its mark, its length and its check number: command and data
            0x520 => j.answer.map_or(0, |f| 1 + f.len as u16),
            0x521..=0x534 => {
                let i = 2 * usize::from(at - 0x521);
                let byte = |i: usize| match &j.answer {
                    Some(f) if i == 0 => f.command,
                    Some(f) if i <= f.len => f.data[i - 1],
                    _ => 0,
                };
                u16::from_be_bytes([byte(i), byte(i + 1)])
            }
            0x600..=0x613 => {
                let i = at - 0x600;
                half(constants(c)[usize::from(i / 2)], i % 2 == 1)
            }
            0x4000 => c.fixed.address,
            0x5000 => KEEP,
            0x8000 => VERSION,
            _ => return None,
        })
    }

    fn write(&mut self, c: &mut Card, at: u16, w: &[u16], keep: &mut bool) -> Result<(), No> {
        // all or nothing: a copy takes the registers one after the other
        let mut i = 0;
        while i < w.len() {
            let a = at.checked_add(i as u16).ok_or(No::Address)?;
            i += self.put(c, a, &w[i..], keep)?;
        }
        Ok(())
    }

    /// Writes one number or one point and gives how many registers it took.
    fn put(&mut self, c: &mut Card, at: u16, w: &[u16], keep: &mut bool) -> Result<usize, No> {
        let one = w[0];
        // numbers of two registers are written whole
        let two = || {
            let [a, b] = w.get(..2).ok_or(No::Value)? else { return Err(No::Value) };
            let mut v = 0;
            set(&mut v, false, *a);
            set(&mut v, true, *b);
            Ok(v)
        };
        match at {
            0x24 => c.edges = one,
            0x100 => {
                let n = between(one, 0, 2)?;
                c.feed(n);
            }
            0x101 => {
                let on = between(one, 0, 1)? == 1;
                c.output(on);
            }
            0x102 => c.want.cell = usize::from(between(one, 1, 2)?) - 1,
            0x103 => c.time = between(one, 20, 2000)?,
            0x104 => {
                c.set_place(two()?);
                return Ok(2);
            }
            0x106 => {
                between(one, 1, 1)?;
                c.tare();
            }
            0x200 => {
                let n = between(one, 0, 9)?;
                c.start(n);
            }
            0x203 => c.job.index = between(one, 0, POINTS as u16 - 1)?,
            0x204 => {
                c.job.given.0 = two()?;
                return Ok(2);
            }
            0x206 => {
                c.job.given.1 = two()?;
                return Ok(2);
            }
            0x208 => c.job.source = between(one, 0, 2)?,
            0x209 => c.job.points = between(one, 2, POINTS as u16)?,
            0x20A => c.job.means = between(one, 0, 7)?,
            0x300..=0x3FF if at % 8 == 0 => {
                let w = w.get(..8).ok_or(No::Value)?;
                let long = |i: usize| (u32::from(w[i]) << 16 | u32::from(w[i + 1])) as i32;
                let p = Point {
                    raw: long(0),
                    value: long(2),
                    spread: w[4],
                    warm: w[5] as i16,
                    out: w[6],
                    taken: between(w[7], 0, 1)? == 1,
                };
                c.job.write_point(usize::from(at - 0x300) / 8, p);
                return Ok(8);
            }
            0x500 => {
                let n = usize::from(between(one, 1, 1 + sense::DATA as u16)?);
                if c.job.state == 1 {
                    return Err(No::Value); // a job is talking
                }
                let byte = |i: usize| self.send[i / 2].to_be_bytes()[i % 2];
                let mut data = [0; sense::DATA];
                (1..n).for_each(|i| data[i - 1] = byte(i));
                c.start(0);
                (c.job.answer, c.job.free) = (None, Some(Frame::new(byte(0), &data[..n - 1])));
                self.count = one;
            }
            0x501..=0x514 => self.send[usize::from(at - 0x501)] = one,
            0x600..=0x613 if at % 2 == 0 => {
                let i = usize::from(at - 0x600) / 2;
                let v = two()?;
                let (least, most) = match i {
                    0 | 2 => (1, 2_000_000),
                    1 | 3 => (1, 10_000_000),
                    _ => (-20_000, 20_000),
                };
                if !(least..=most).contains(&v) {
                    return Err(No::Value);
                }
                *constant(c, i) = v;
                return Ok(2);
            }
            0x4000 => c.fixed.address = between(one, 1, FRESH)?,
            0x5000 => {
                between(one, KEEP, KEEP)?;
                c.known = true;
                *keep = true;
            }
            _ => return Err(No::Address),
        }
        Ok(1)
    }
}

fn constants(c: &Card) -> [i32; 10] {
    let f = &c.fixed;
    let [a, b] = f.cell;
    [a.0, a.1, b.0, b.1, f.out.0, f.out.1, f.ring.0, f.ring.1, f.bridge[0], f.bridge[1]]
}

fn constant(c: &mut Card, i: usize) -> &mut i32 {
    let f = &mut c.fixed;
    match i {
        0 => &mut f.cell[0].0,
        1 => &mut f.cell[0].1,
        2 => &mut f.cell[1].0,
        3 => &mut f.cell[1].1,
        4 => &mut f.out.0,
        5 => &mut f.out.1,
        6 => &mut f.ring.0,
        7 => &mut f.ring.1,
        8 => &mut f.bridge[0],
        _ => &mut f.bridge[1],
    }
}
