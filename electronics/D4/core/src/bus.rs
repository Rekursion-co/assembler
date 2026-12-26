//! The network side: states of the line, mailbox with the list of objects, process data. After ETG.1000.6, as far as this board needs it.

use crate::board::{Abort, Board};
use crate::lan9252::{Chip, Dead, Wire};

/// Reaches the board, whose fast part runs in between.
pub trait Door {
    fn open<R>(&self, f: impl FnOnce(&mut Board) -> R) -> R;
}

pub const INIT: u8 = 1;
pub const PREOP: u8 = 2;
pub const BOOT: u8 = 3;
pub const SAFEOP: u8 = 4;
pub const OP: u8 = 8;

/// Places in the memory of the network chip: mailbox to the drive, mailbox back, process data to the drive, process data back.
pub const PLACE: [u16; 4] = [0x1000, 0x1080, 0x1100, 0x1400];
pub const MAIL: usize = 128;

/// Reasons for a refused state, register 0134h.
pub mod reason {
    pub const NOT_ALLOWED: u16 = 0x11;
    pub const UNKNOWN: u16 = 0x12;
    pub const NO_BOOT: u16 = 0x13;
    pub const MAILBOX: u16 = 0x16;
    pub const WATCHDOG: u16 = 0x1B;
    pub const OUTPUTS: u16 = 0x1D;
    pub const INPUTS: u16 = 0x1E;
    pub const CLOCK: u16 = 0x36;
}

mod reg {
    pub const CONTROL: u16 = 0x0120;
    pub const STATUS: u16 = 0x0130;
    pub const CODE: u16 = 0x0134;
    pub const EVENT: u16 = 0x0220;
    pub const WATCHDOG: u16 = 0x0440;
    pub const SYNC: u16 = 0x0800;
    pub const CLOCK: u16 = 0x0981;
    pub const CLOCK_TIME: u16 = 0x09A0;
}

pub struct Bus<W: Wire> {
    pub chip: Chip<W>,
    alive: bool,
    pub state: u8,
    pub error: bool,
    pub code: u16,
    /// The common clock of the line gives the tick.
    clock: bool,
    ticks: u32,
    /// Process data has come since operation began.
    seen: bool,
    out: usize,
    back: usize,
    mail: [u8; MAIL],
    /// The answer waits until the control program has fetched the one before.
    waits: bool,
    number: u8,
}

impl<W: Wire> Bus<W> {
    pub const fn new(wire: W) -> Self {
        Bus {
            chip: Chip::new(wire),
            alive: false,
            state: INIT,
            error: false,
            code: 0,
            clock: false,
            ticks: 0,
            seen: false,
            out: 0,
            back: 0,
            mail: [0; MAIL],
            waits: false,
            number: 0,
        }
    }

    /// Looks what is new. To be called again and again, at least every 0.3 ms.
    pub fn poll(&mut self, door: &impl Door) {
        if self.round(door).is_err() {
            self.alive = false;
            self.state = INIT;
            door.open(Board::alone);
        }
    }

    fn round(&mut self, door: &impl Door) -> Result<(), Dead> {
        if !self.alive {
            if !self.chip.ready() {
                return Ok(());
            }
            self.alive = true;
            self.tell(INIT, 0)?;
        }
        let event = self.chip.read(reg::EVENT, 4)?;
        if event & 1 != 0 {
            let wish = self.chip.read(reg::CONTROL, 2)? as u8;
            self.wish(wish, door)?;
        }
        if self.state >= PREOP {
            self.letters(event & 0x100 != 0, door)?;
        }
        if self.state >= SAFEOP {
            self.values(event & 0x400 != 0, door)?;
        }
        Ok(())
    }

    fn tell(&mut self, state: u8, code: u16) -> Result<(), Dead> {
        self.state = state;
        self.error = code != 0;
        self.code = code;
        self.chip.write(reg::CODE, 2, code as u32)?;
        self.chip.write(reg::STATUS, 2, (state | if code != 0 { 0x10 } else { 0 }) as u32)
    }

    fn wish(&mut self, wish: u8, door: &impl Door) -> Result<(), Dead> {
        if self.error && wish & 0x10 == 0 {
            return Ok(()); // the control program has not yet said that it knows of the error
        }
        let (now, to) = (self.state, wish & 0x0F);
        let bad = match to {
            INIT => 0,
            BOOT => reason::NO_BOOT,
            PREOP if now == INIT => self.good_mailbox()?,
            SAFEOP if now == PREOP => self.good_values(door)?,
            PREOP | SAFEOP | OP if to <= now || now == SAFEOP => 0,
            PREOP | SAFEOP | OP => reason::NOT_ALLOWED,
            _ => reason::UNKNOWN,
        };
        if bad != 0 {
            return self.tell(now, bad);
        }
        if now == OP && to != OP {
            door.open(Board::alone);
        }
        if to < PREOP {
            self.waits = false;
        }
        self.seen &= to == OP;
        self.tell(to, 0)
    }

    /// Settings of one of the four channels of the network chip: place, length, kind, in use.
    fn channel(&mut self, k: u16) -> Result<(u16, usize, u8, bool), Dead> {
        let a = self.chip.read(reg::SYNC + 8 * k, 4)?;
        let b = self.chip.read(reg::SYNC + 8 * k + 4, 4)?;
        Ok((a as u16, (a >> 16) as usize, b as u8 & 0x0F, b >> 16 & 1 != 0))
    }

    fn good_mailbox(&mut self) -> Result<u16, Dead> {
        let good = self.channel(0)? == (PLACE[0], MAIL, 6, true) && self.channel(1)? == (PLACE[1], MAIL, 2, true);
        Ok(if good { 0 } else { reason::MAILBOX })
    }

    fn good_values(&mut self, door: &impl Door) -> Result<u16, Dead> {
        let (out, back) = door.open(|b| (b.map.bytes(0), b.map.bytes(1)));
        if self.channel(2)? != (PLACE[2], out, 4, true) || out == 0 || out > 64 {
            return Ok(reason::OUTPUTS);
        }
        if self.channel(3)? != (PLACE[3], back, 0, true) || back == 0 || back > 128 {
            return Ok(reason::INPUTS);
        }
        self.clock = self.chip.read(reg::CLOCK, 1)? & 3 == 3;
        if self.clock && self.chip.read(reg::CLOCK_TIME, 4)? != (crate::CYCLE * 1e9) as u32 {
            return Ok(reason::CLOCK);
        }
        (self.out, self.back) = (out, back);
        self.send(door)?;
        Ok(0)
    }

    fn send(&mut self, door: &impl Door) -> Result<(), Dead> {
        let mut b = [0; 128];
        let ticks = door.open(|x| {
            x.give(&mut b);
            x.ticks
        });
        self.ticks = ticks;
        self.chip.store(PLACE[3], &b[..self.back.next_multiple_of(4)])
    }

    fn values(&mut self, new: bool, door: &impl Door) -> Result<(), Dead> {
        if new {
            let mut b = [0; 64];
            self.chip.load(PLACE[2], &mut b[..self.out.next_multiple_of(4)])?;
            if self.state == OP {
                self.seen = true;
                let (n, clock) = (self.out, self.clock);
                door.open(|x| {
                    x.take(&b[..n]);
                    if !clock {
                        x.sync();
                    }
                });
            }
        }
        if door.open(|x| x.ticks) != self.ticks || new && !self.clock {
            self.send(door)?;
        }
        if self.seen && self.chip.read(reg::WATCHDOG, 2)? & 1 == 0 {
            self.seen = false;
            door.open(Board::alone);
            self.tell(SAFEOP, reason::WATCHDOG)?;
        }
        Ok(())
    }

    fn letters(&mut self, new: bool, door: &impl Door) -> Result<(), Dead> {
        // the control program did not get the last answer and asks for it again
        let b = self.chip.read(reg::SYNC + 8 + 4, 4)?;
        let (full, asks, done) = (b >> 8 & 8 != 0, b >> 17 & 1, b >> 25 & 1);
        if asks != done {
            let mail = self.mail;
            self.chip.store(PLACE[1], &mail)?;
            self.chip.write(reg::SYNC + 8 + 7, 1, asks << 1)?;
            self.waits = false;
            return Ok(());
        }
        if self.waits && !full {
            self.waits = false;
            let mail = self.mail;
            self.chip.store(PLACE[1], &mail)?;
        } else if new && !self.waits {
            let mut ask = [0; MAIL];
            self.chip.load(PLACE[0], &mut ask)?;
            let set = self.state == PREOP;
            let mut mail = [0; MAIL];
            if door.open(|x| answer(x, set, &ask, &mut mail)) {
                self.number = self.number % 7 + 1;
                mail[5] |= self.number << 4;
                self.mail = mail;
                self.waits = true;
            }
        }
        Ok(())
    }
}

fn word(b: &[u8], at: usize) -> u16 {
    u16::from_le_bytes([b[at], b[at + 1]])
}

/// Length, kind, first word and the rest. Kind 0 is an error, 3 the list of objects.
fn letter(to: &mut [u8; MAIL], kind: u8, first: u16, body: &[u8]) -> bool {
    to[..2].copy_from_slice(&(2 + body.len() as u16).to_le_bytes());
    to[5] = kind;
    to[6..8].copy_from_slice(&first.to_le_bytes());
    to[8..8 + body.len()].copy_from_slice(body);
    true
}

/// Answers one letter. Gives false if there is nothing to say.
pub fn answer(board: &mut Board, set: bool, ask: &[u8; MAIL], to: &mut [u8; MAIL]) -> bool {
    let n = word(ask, 0) as usize;
    if ask[5] & 0x0F != 3 {
        return letter(to, 0, 1, &[2, 0]); // only the list of objects is served here
    }
    if n < 10 {
        return letter(to, 0, 1, &[6, 0]);
    }
    if n + 6 > MAIL {
        return letter(to, 0, 1, &[8, 0]);
    }
    let service = word(ask, 6) >> 12;
    if service == 8 {
        let b = 0x0601_0000u32.to_le_bytes();
        return letter(to, 3, 8 << 12, &[7, 0, 0, 0, b[0], b[1], b[2], b[3]]); // the list itself is in the file for the control program
    }
    if service != 2 {
        return letter(to, 0, 1, &[4, 0]);
    }
    let (order, index, sub) = (ask[8], word(ask, 9), ask[11]);
    let head = |first: u8| [first, ask[9], ask[10], ask[11]];
    let data = &ask[12..];
    let all = order & 0x10 != 0; // a whole object in one letter
    let result = match order >> 5 {
        1 if all => Err(0x0601_0000),
        1 if order & 2 != 0 => {
            let n = if order & 1 != 0 { 4 - (order >> 2 & 3) as usize } else { 4 };
            board.write(index, sub, &data[..n], set).map_err(|e| e as u32)
        }
        1 => {
            let size = u32::from_le_bytes([data[0], data[1], data[2], data[3]]) as usize;
            if size > n - 10 {
                Err(Abort::Length as u32)
            } else {
                board.write(index, sub, &data[4..4 + size], set).map_err(|e| e as u32)
            }
        }
        2 if all => Err(0x0601_0000),
        2 => {
            let mut b = [0; 72];
            match board.read(index, sub, &mut b[8..]) {
                Ok(size) if size <= 4 => {
                    b.copy_within(8..12, 4);
                    b[..4].copy_from_slice(&head(0x43 | (4 - size as u8) << 2));
                    return letter(to, 3, 3 << 12, &b[..8]);
                }
                Ok(size) => {
                    b[..4].copy_from_slice(&head(0x41));
                    b[4..8].copy_from_slice(&(size as u32).to_le_bytes());
                    return letter(to, 3, 3 << 12, &b[..8 + size]);
                }
                Err(e) => Err(e as u32),
            }
        }
        4 => return false, // the control program gives up an order
        _ => Err(Abort::Command as u32),
    };
    let mut b = [0; 8];
    match result {
        Ok(()) => {
            b[..4].copy_from_slice(&head(0x60));
            letter(to, 3, 3 << 12, &b)
        }
        Err(e) => {
            b[..4].copy_from_slice(&head(0x80));
            b[4..].copy_from_slice(&e.to_le_bytes());
            letter(to, 3, 2 << 12, &b)
        }
    }
}
