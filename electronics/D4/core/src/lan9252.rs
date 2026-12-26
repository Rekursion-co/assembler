//! The network chip LAN9252 on its serial port, after data sheet DS00001909A.
//!
//! Its registers are read directly. Those of the EtherCAT part, and its memory, sit behind a window: write a command, wait, fetch the data.

/// The wires to the chip: pull the select line low, exchange all bytes, let it go.
pub trait Wire {
    fn swap(&mut self, data: &mut [u8]);
}

const READ: u8 = 0x03;
const WRITE: u8 = 0x02;

pub mod reg {
    pub const BYTE_TEST: u16 = 0x064;
    pub const HW_CFG: u16 = 0x074;
    pub const RESET: u16 = 0x1F8;
    pub const CSR_DATA: u16 = 0x300;
    pub const CSR_CMD: u16 = 0x304;
    pub const RD_PLACE: u16 = 0x308;
    pub const RD_CMD: u16 = 0x30C;
    pub const WR_PLACE: u16 = 0x310;
    pub const WR_CMD: u16 = 0x314;
    pub const RD_FIFO: u16 = 0x000;
    pub const WR_FIFO: u16 = 0x020;
}

const BUSY: u32 = 1 << 31;
/// Words that the window for memory holds.
const FIFO: usize = 16;

/// The chip gave no answer in time.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Dead;

pub struct Chip<W: Wire> {
    pub wire: W,
}

impl<W: Wire> Chip<W> {
    pub const fn new(wire: W) -> Self {
        Chip { wire }
    }

    /// A register of the chip itself.
    pub fn get(&mut self, at: u16) -> u32 {
        let mut b = [READ, (at >> 8) as u8, at as u8, 0, 0, 0, 0];
        self.wire.swap(&mut b);
        u32::from_le_bytes([b[3], b[4], b[5], b[6]])
    }

    pub fn put(&mut self, at: u16, v: u32) {
        let v = v.to_le_bytes();
        self.wire.swap(&mut [WRITE, (at >> 8) as u8, at as u8, v[0], v[1], v[2], v[3]]);
    }

    fn wait(&mut self, at: u16, done: impl Fn(u32) -> bool) -> Result<u32, Dead> {
        for _ in 0..200 {
            let v = self.get(at);
            if done(v) {
                return Ok(v);
            }
        }
        Err(Dead)
    }

    /// The chip runs and has read its memory.
    pub fn ready(&mut self) -> bool {
        self.get(reg::BYTE_TEST) == 0x8765_4321 && self.get(reg::HW_CFG) & 1 << 27 != 0
    }

    /// A register of the EtherCAT part: 1, 2 or 4 bytes.
    pub fn read(&mut self, at: u16, size: u32) -> Result<u32, Dead> {
        self.put(reg::CSR_CMD, BUSY | 1 << 30 | size << 16 | at as u32);
        self.wait(reg::CSR_CMD, |v| v & BUSY == 0)?;
        let v = self.get(reg::CSR_DATA);
        Ok(if size == 4 { v } else { v & ((1 << (8 * size)) - 1) })
    }

    pub fn write(&mut self, at: u16, size: u32, v: u32) -> Result<(), Dead> {
        self.put(reg::CSR_DATA, v);
        self.put(reg::CSR_CMD, BUSY | size << 16 | at as u32);
        self.wait(reg::CSR_CMD, |v| v & BUSY == 0).map(|_| ())
    }

    /// Reads from the memory of the EtherCAT part. Place and length are multiples of 4.
    pub fn load(&mut self, at: u16, to: &mut [u8]) -> Result<(), Dead> {
        for (k, part) in to.chunks_mut(4 * FIFO).enumerate() {
            let n = part.len();
            self.put(reg::RD_CMD, 1 << 30); // forget what an earlier read has left
            self.put(reg::RD_PLACE, (n as u32) << 16 | (at as u32 + (k * 4 * FIFO) as u32));
            self.put(reg::RD_CMD, BUSY);
            self.wait(reg::RD_CMD, |v| (v >> 8 & 0x1F) as usize * 4 >= n)?;
            let mut b = [0; 3 + 4 * FIFO];
            b[..3].copy_from_slice(&[READ, (reg::RD_FIFO >> 8) as u8, reg::RD_FIFO as u8]);
            self.wire.swap(&mut b[..3 + n]);
            part.copy_from_slice(&b[3..3 + n]);
        }
        Ok(())
    }

    pub fn store(&mut self, at: u16, from: &[u8]) -> Result<(), Dead> {
        for (k, part) in from.chunks(4 * FIFO).enumerate() {
            let n = part.len();
            self.put(reg::WR_CMD, 1 << 30);
            self.put(reg::WR_PLACE, (n as u32) << 16 | (at as u32 + (k * 4 * FIFO) as u32));
            self.put(reg::WR_CMD, BUSY);
            self.wait(reg::WR_CMD, |v| (v >> 8 & 0x1F) as usize * 4 >= n)?;
            let mut b = [0; 3 + 4 * FIFO];
            b[..3].copy_from_slice(&[WRITE, (reg::WR_FIFO >> 8) as u8, reg::WR_FIFO as u8]);
            b[3..3 + n].copy_from_slice(part);
            self.wire.swap(&mut b[..3 + n]);
        }
        Ok(())
    }
}
