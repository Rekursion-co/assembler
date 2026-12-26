//! The memory chip beside the network chip (EEPROM of 16 kbit). The network chip loads its settings from it at the start and stays deaf for the processor until
//! they are right. So the processor holds the network chip in reset, reads the memory over the two wires, and writes it when something else stands in it.

/// Made by esi.py. The serial number is 0 in it.
pub const IMAGE: [u8; SIZE] = *include_bytes!("memory.bin");
pub const SIZE: usize = 768;
/// Bytes that the chip takes at once.
pub const PAGE: usize = 16;

/// The two wires. Both are pulled up on the board. true: let go.
pub trait Two {
    fn clock(&mut self, high: bool);
    fn data(&mut self, high: bool);
    fn sees(&mut self) -> bool;
    /// A quarter of a bit, 2.5 us or more.
    fn wait(&mut self);
}

/// The chip did not answer.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Silent;

/// The image for this board: with its serial number, and with the address that a control program may have given it (word 4).
pub fn image(serial: u32, found: &[u8; SIZE]) -> [u8; SIZE] {
    let mut m = IMAGE;
    if crc(&found[..14]) == found[14] && found[..8] == m[..8] {
        m[8..10].copy_from_slice(&found[8..10]);
    }
    m[14] = crc(&m[..14]);
    m[28..32].copy_from_slice(&serial.to_le_bytes());
    m
}

/// Sum over the settings, x8 + x2 + x + 1 from FFh.
pub fn crc(data: &[u8]) -> u8 {
    data.iter().fold(0xFF, |c, b| (0..8).fold(c ^ b, |c, _| if c & 0x80 != 0 { c << 1 ^ 0x07 } else { c << 1 }))
}

pub struct Memory<W: Two> {
    pub wire: W,
}

impl<W: Two> Memory<W> {
    fn bit(&mut self, out: bool) -> bool {
        let w = &mut self.wire;
        w.data(out);
        w.wait();
        w.clock(true);
        w.wait();
        let seen = w.sees();
        w.wait();
        w.clock(false);
        w.wait();
        seen
    }

    fn start(&mut self) {
        let w = &mut self.wire;
        w.data(true);
        w.wait();
        w.clock(true);
        w.wait();
        w.data(false);
        w.wait();
        w.clock(false);
        w.wait();
    }

    fn stop(&mut self) {
        let w = &mut self.wire;
        w.data(false);
        w.wait();
        w.clock(true);
        w.wait();
        w.data(true);
        w.wait();
    }

    fn send(&mut self, b: u8) -> Result<(), Silent> {
        for k in (0..8).rev() {
            self.bit(b >> k & 1 != 0);
        }
        if self.bit(true) { Err(Silent) } else { Ok(()) }
    }

    /// Address of the chip with three bits of the place in it, then the rest of the place.
    fn place(&mut self, at: usize) -> Result<(), Silent> {
        self.start();
        self.send(0xA0 | (at >> 7) as u8 & 0x0E)?;
        self.send(at as u8)
    }

    /// Ends whatever the chip was doing when the processor was reset.
    pub fn free(&mut self) {
        for _ in 0..9 {
            self.bit(true);
        }
        self.stop();
    }

    pub fn read(&mut self, to: &mut [u8; SIZE]) -> Result<(), Silent> {
        let r = self.place(0).and_then(|_| {
            self.start();
            self.send(0xA1)
        });
        if r.is_ok() {
            for (n, b) in to.iter_mut().enumerate() {
                *b = (0..8).fold(0, |v, _| v << 1 | self.bit(true) as u8);
                self.bit(n == SIZE - 1);
            }
        }
        self.stop();
        r
    }

    /// Writes the pages that differ.
    pub fn write(&mut self, new: &[u8; SIZE], old: &[u8; SIZE]) -> Result<(), Silent> {
        for (n, (page, was)) in new.chunks(PAGE).zip(old.chunks(PAGE)).enumerate() {
            if page == was {
                continue;
            }
            let r = self.place(n * PAGE).and_then(|_| page.iter().try_for_each(|b| self.send(*b)));
            self.stop();
            r?;
            // the chip is deaf until the page is burned, 5 ms at most: 100 tries of 0.1 ms
            let mut tries = 0;
            while self.place(0).is_err() {
                self.stop();
                tries += 1;
                if tries > 100 {
                    return Err(Silent);
                }
            }
            self.stop();
        }
        Ok(())
    }

    /// Reads, compares and writes what is wrong. Gives true if it had to write.
    pub fn set(&mut self, serial: u32) -> Result<bool, Silent> {
        let mut old = [0; SIZE];
        self.free();
        self.read(&mut old)?;
        let new = image(serial, &old);
        if new == old {
            return Ok(false);
        }
        self.write(&new, &old)?;
        self.read(&mut old)?;
        if old == new { Ok(true) } else { Err(Silent) }
    }
}
