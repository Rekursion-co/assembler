//! The whole board: four axes, supply, braking resistor, temperatures, and the list of objects that the network sees.

use crate::RATE;
use crate::axis::{Axis, Out, State, error};
use crate::motor::Sense;

pub const AXES: usize = 4;

/// What the converters and counters of the chip give in one period.
#[derive(Clone, Copy, Debug, Default)]
pub struct Inputs {
    /// Currents of the windings A and B of each motor, A.
    pub amp: [[f32; 2]; AXES],
    pub count: [i32; AXES],
    /// The fast switch-off of this motor has fired: too much current in one of its shunts.
    pub trip: [bool; AXES],
    pub bus: f32,
    /// 24 V of the brakes and switches.
    pub aux: f32,
    /// Home inputs, V at the plug.
    pub home: [f32; AXES],
    /// Two places on the board, C.
    pub hot: [f32; 2],
    /// Current of all brakes together, A.
    pub brakes: f32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Outputs {
    pub axis: [Out; AXES],
    /// The braking resistor takes current.
    pub clamp: bool,
}

/// Limits, V. The parts stand 100 V.
pub const LOW_OFF: f32 = 24.0;
pub const LOW_ON: f32 = 44.0;
/// Below this the supply has gone. The capacitors still hold the axis while its brake shuts.
pub const FADES: f32 = 42.0;
pub const CLAMP_ON: f32 = 52.5;
pub const CLAMP_OFF: f32 = 51.0;
pub const HIGH: f32 = 60.0;
/// Heat that the braking resistor may hold above rest, J, and what it gives off, W. Outside: 22 ohm, 10 W.
pub const CLAMP_JOULE: f32 = 60.0;
pub const CLAMP_WATT: f32 = 8.0;
pub const CLAMP_OHM: f32 = 22.0;
/// The board is too hot, C.
pub const HOT: f32 = 95.0;

pub struct Board {
    pub axis: [Axis; AXES],
    pub now: Inputs,
    pub volts: bool,
    clamp: bool,
    joule: f32,
    high: u32,
    low: u32,
    fade: u32,
    tick: u32,
    /// Ticks of the common clock.
    pub ticks: u32,
    /// Periods since the last targets came.
    quiet: u32,
    /// The control program sent targets since the last tick of the common clock.
    pub fresh: bool,
    pub identity: Identity,
    pub map: Map,
    pub test: Watched,
}

/// Object 1018h.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Identity {
    pub vendor: u32,
    pub product: u32,
    pub revision: u32,
    pub serial: u32,
}

/// Values since the start, for the first tests.
#[derive(Clone, Copy, Debug, Default)]
pub struct Watched {
    pub bus_high: f32,
    pub hot_high: f32,
    pub clamps: u32,
}

/// Process data: the entries of the three groups 1600h, 1A00h and 1A01h, and which groups are in use.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Map {
    pub pdo: [[u32; MOST_ENTRIES]; 3],
    pub size: [u8; 3],
    /// 1C12h and 1C13h.
    pub sync: [[u16; 2]; 2],
    pub used: [u8; 2],
}

pub const MOST_ENTRIES: usize = 12;
pub const PDO: [u16; 3] = [0x1600, 0x1A00, 0x1A01];

impl Map {
    pub const fn new() -> Self {
        let mut m =
            Map { pdo: [[0; MOST_ENTRIES]; 3], size: [8, 8, 8], sync: [[0x1600, 0], [0x1A00, 0x1A01]], used: [1, 2] };
        let mut k = 0;
        while k < AXES {
            let o = 0x0800_0000 * k as u32;
            m.pdo[0][2 * k] = 0x6040_0010 + o;
            m.pdo[0][2 * k + 1] = 0x607A_0020 + o;
            let (g, i) = (1 + k / 2, (k % 2) * 4);
            m.pdo[g][i] = 0x6041_0010 + o;
            m.pdo[g][i + 1] = 0x6064_0020 + o;
            m.pdo[g][i + 2] = 0x603F_0010 + o;
            m.pdo[g][i + 3] = 0x60FD_0020 + o;
            k += 1;
        }
        m
    }

    /// Entries of one direction in the order of the wire: 0 to the drive, 1 from the drive.
    pub fn entries(&self, way: usize) -> impl Iterator<Item = u32> + '_ {
        (0..self.used[way].min(2) as usize).flat_map(move |i| {
            let g = PDO.iter().position(|p| *p == self.sync[way][i]).unwrap_or(0);
            (0..self.size[g].min(MOST_ENTRIES as u8) as usize).map(move |k| self.pdo[g][k])
        })
    }

    /// Bytes of one direction.
    pub fn bytes(&self, way: usize) -> usize {
        self.entries(way).map(|e| (e & 0xFF) as usize / 8).sum()
    }
}

impl Default for Map {
    fn default() -> Self {
        Self::new()
    }
}

impl Default for Board {
    fn default() -> Self {
        Self::new(Identity::default())
    }
}

/// Why an object is refused: the codes of the standard for CoE.
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(u32)]
pub enum Abort {
    Command = 0x0504_0001,
    ReadOnly = 0x0601_0002,
    NoObject = 0x0602_0000,
    NoMap = 0x0604_0041,
    MapTooLong = 0x0604_0042,
    Length = 0x0607_0010,
    NoSub = 0x0609_0011,
    Value = 0x0609_0030,
    State = 0x0800_0022,
}

impl Board {
    pub const fn new(identity: Identity) -> Self {
        let mut axis = [Axis::new(), Axis::new(), Axis::new(), Axis::new()];
        // the pushes that prove an encoder come in another order on every board
        axis[0].motor.dice = identity.serial.wrapping_mul(4);
        axis[1].motor.dice = identity.serial.wrapping_mul(4).wrapping_add(1);
        axis[2].motor.dice = identity.serial.wrapping_mul(4).wrapping_add(2);
        axis[3].motor.dice = identity.serial.wrapping_mul(4).wrapping_add(3);
        Board {
            axis,
            now: Inputs {
                amp: [[0.0; 2]; AXES],
                count: [0; AXES],
                trip: [false; AXES],
                bus: 0.0,
                aux: 0.0,
                home: [0.0; AXES],
                hot: [0.0; 2],
                brakes: 0.0,
            },
            volts: false,
            clamp: false,
            joule: 0.0,
            high: 0,
            low: 0,
            fade: 0,
            tick: 0,
            ticks: 0,
            quiet: 0,
            fresh: false,
            identity,
            map: Map::new(),
            test: Watched { bus_high: 0.0, hot_high: 0.0, clamps: 0 },
        }
    }

    /// Everything in one period of the bridges, 40 us.
    pub fn fast(&mut self, i: Inputs) -> Outputs {
        self.now = i;
        self.tick = self.tick.wrapping_add(1);
        self.supply(i.bus);
        // does not trust the network chip to notice that the line is dead
        self.quiet = self.quiet.saturating_add(1);
        if self.quiet == RATE / 10 {
            self.alone();
        }
        let hot = i.hot[0].max(i.hot[1]);
        if self.tick % 25 == 0 {
            self.test.hot_high = self.test.hot_high.max(hot);
            for (a, v) in self.axis.iter_mut().zip(i.home) {
                a.home = if a.home { v > 5.0 } else { v > 9.0 };
                if hot > HOT {
                    a.give_up(error::HOT);
                }
            }
        }
        let mut out = Outputs { clamp: self.clamp, ..Default::default() };
        // motors with neighbouring plugs never prove their encoders at the same time: motors 1 and 3, then 2 and 4. An encoder in the plug of its
        // neighbour stands still then
        let any = |odd: usize, what: fn((bool, bool)) -> bool| {
            self.axis.iter().skip(odd).step_by(2).any(|a| what(a.motor.proving()))
        };
        let odd = any(1, |p| p.1) || !any(0, |p| p.1) && !any(0, |p| p.0);
        for (k, a) in self.axis.iter_mut().enumerate() {
            if i.trip[k] && a.state != State::Fault {
                a.drop_dead(error::SHORT);
            }
            let s = Sense {
                a: i.amp[k][0],
                b: i.amp[k][1],
                count: i.count[k],
                bus: i.bus,
                free: false,
                turn: (k % 2 == 1) == odd,
            };
            out.axis[k] = a.fast(s, self.volts);
        }
        out
    }

    fn supply(&mut self, v: f32) {
        self.test.bus_high = self.test.bus_high.max(v);
        // too low: a stop has cut the supply
        self.low = if v < LOW_OFF { self.low + 1 } else { 0 };
        if self.low == 3 {
            self.axis.iter_mut().for_each(Axis::no_volts);
        } else if !self.volts && v > LOW_ON && v < HIGH - 4.0 {
            self.volts = true;
        }
        self.fade = if v < FADES { self.fade + 1 } else { 0 };
        if self.volts && self.fade == 5 {
            self.volts = false;
            self.axis.iter_mut().for_each(Axis::let_go);
        }
        // too high: a load that comes down feeds the supply. The resistor may not burn if the supply itself is set too high
        let t = 1.0 / RATE as f32;
        self.joule = (self.joule + t * (if self.clamp { v * v / CLAMP_OHM } else { 0.0 } - CLAMP_WATT)).max(0.0);
        let was = self.clamp;
        self.clamp = v > CLAMP_ON || self.clamp && v > CLAMP_OFF;
        if self.joule > CLAMP_JOULE {
            self.clamp = false;
        }
        self.test.clamps += (self.clamp && !was) as u32;
        self.high = if v > HIGH { self.high + 1 } else { 0 };
        if self.high >= 3 {
            for a in self.axis.iter_mut().filter(|a| a.state != State::Off && a.state != State::Fault) {
                a.drop_dead(error::HIGH);
            }
        }
    }

    /// Periods of the bridges since the start.
    pub fn age(&self) -> u32 {
        self.tick
    }

    /// Tick of the common clock of the line, every 4 ms: all motors take their targets at the same moment.
    pub fn sync(&mut self) {
        self.ticks = self.ticks.wrapping_add(1);
        let fresh = core::mem::take(&mut self.fresh);
        self.axis.iter_mut().for_each(|a| a.sync(fresh));
    }

    /// The network fell out of operation.
    pub fn alone(&mut self) {
        self.axis.iter_mut().for_each(Axis::alone);
    }

    /// Number of the axis and of the object of the first axis.
    fn split(index: u16) -> Option<(usize, u16)> {
        let from = match index {
            0x2000..=0x3FFF => 0x2000,
            0x6000..=0x7FFF => 0x6000,
            _ => return None,
        };
        let k = (index - from) / 0x800;
        Some((k as usize, index - 0x800 * k))
    }

    /// Reads an object into a buffer. Gives its length.
    pub fn read(&self, index: u16, sub: u8, to: &mut [u8]) -> Result<usize, Abort> {
        let mut put = |v: u32, n: usize| {
            to[..n].copy_from_slice(&v.to_le_bytes()[..n]);
            Ok(n)
        };
        let id = self.identity;
        match (index, sub) {
            (0x1000, 0) => return put(0x0004_0192, 4), // step motors after profile 402
            (0x1001, 0) => return put(self.axis.iter().any(|a| a.state == State::Fault) as u32, 1),
            (0x1008, 0) => return text(to, b"Assembler step drive D4"),
            (0x1009, 0) => return text(to, b"1"),
            (0x100A, 0) => return text(to, env!("CARGO_PKG_VERSION").as_bytes()),
            (0x1018, 0) => return put(4, 1),
            (0x1018, 1) => return put(id.vendor, 4),
            (0x1018, 2) => return put(id.product, 4),
            (0x1018, 3) => return put(id.revision, 4),
            (0x1018, 4) => return put(id.serial, 4),
            (0x1C00, 0) => return put(4, 1),
            (0x1C00, 1..=4) => return put(sub as u32, 1), // mailbox out, mailbox in, process data out, process data in
            (0x1C12 | 0x1C13, 0) => return put(self.map.used[index as usize - 0x1C12] as u32, 1),
            (0x1C12 | 0x1C13, 1..=2) => {
                let v = self.map.sync[index as usize - 0x1C12][sub as usize - 1];
                return if index == 0x1C12 && sub == 2 { Err(Abort::NoSub) } else { put(v as u32, 2) };
            }
            (0x1600 | 0x1A00 | 0x1A01, _) => {
                let g = PDO.iter().position(|p| *p == index).unwrap_or(0);
                return match sub {
                    0 => put(self.map.size[g] as u32, 1),
                    n if n as usize <= MOST_ENTRIES => put(self.map.pdo[g][n as usize - 1], 4),
                    _ => Err(Abort::NoSub),
                };
            }
            // the board itself, for the first tests: supply, 24 V, both temperatures, brakes, highest supply
            (0x2F00, 0) => return put(7, 1),
            (0x2F00, 1) => return put((self.now.bus * 1000.0) as u32, 4),
            (0x2F00, 2) => return put((self.now.aux * 1000.0) as u32, 4),
            (0x2F00, 3 | 4) => return put((self.now.hot[sub as usize - 3] * 10.0) as i32 as u32, 4),
            (0x2F00, 5) => return put((self.now.brakes * 1000.0) as i32 as u32, 4),
            (0x2F00, 6) => return put((self.test.bus_high * 1000.0) as u32, 4),
            (0x2F00, 7) => return put(self.test.clamps, 4),
            (0x1000 | 0x1001 | 0x1008..=0x100A | 0x1018 | 0x1C00 | 0x1C12 | 0x1C13 | 0x2F00, _) => {
                return Err(Abort::NoSub);
            }
            (0x1000..=0x1FFF, _) => return Err(Abort::NoObject),
            _ => {}
        }
        let (k, i) = Self::split(index).ok_or(Abort::NoObject)?;
        let a = self.axis.get(k).ok_or(Abort::NoObject)?;
        let t = &a.table;
        match (i, sub) {
            (0x603F, 0) => put(a.error as u32, 2),
            (0x6040, 0) => put(a.control as u32, 2),
            (0x6041, 0) => put(a.status(self.volts) as u32, 2),
            (0x6060 | 0x6061, 0) => put(t.mode as u32, 1),
            (0x6062, 0) | (0x607A, 0) => put(a.target as u32, 4),
            (0x6064, 0) => put(a.position() as u32, 4),
            (0x606C, 0) => put(a.motor.speed() as i32 as u32, 4),
            (0x6077, 0) => put((a.motor.iq * 1e6 / t.milliamp.max(1) as f32) as i16 as u32, 2),
            (0x6078, 0) => put((a.motor.iq * 1000.0) as i16 as u32, 2),
            (0x60C2, 0) => put(2, 1),
            (0x60C2, 1..=2) => put(t.period[sub as usize - 1] as u32, 1),
            (0x60F4, 0) => put(a.motor.lag() as i32 as u32, 4),
            (0x60FD, 0) => put(a.inputs(), 4),
            (0x6502, 0) => put(0x80, 4), // only mode 8
            (0x2301, 0) => put(t.loop_kind as u32, 2),
            (0x2302, 0) => put(t.counts as u32, 2),
            (0x2303, 0) => put(t.milliamp as u32, 2),
            (0x230D, 0) => put(t.lag as u32, 2),
            (0x2403, 0) => put(t.brake as u32, 2),
            (0x2404, 0) => put(t.opens as u32, 2),
            (0x2405, 0) => put(t.shuts as u32, 2),
            (0x2510..=0x2513, 0) => put(t.inputs[i as usize - 0x2510] as u32, 2),
            (0x2520, 0) => put(t.output as u32, 2),
            // what the motor has learned: inductance in uH, counts/s2 for one ampere
            (0x2530, 0) => put((a.motor.henry * 1e6) as u32, 4),
            (0x2531, 0) => put(a.motor.kick as u32, 4),
            (0x2301..=0x2531 | 0x603F..=0x6502, s) if s > 0 => Err(Abort::NoSub),
            _ => Err(Abort::NoObject),
        }
    }

    /// Writes an object. set: the line is being set up, so the process data may change.
    pub fn write(&mut self, index: u16, sub: u8, from: &[u8], set: bool) -> Result<(), Abort> {
        let need = |n: usize| if from.len() == n { Ok(()) } else { Err(Abort::Length) };
        let mut b = [0; 4];
        b[..from.len().min(4)].copy_from_slice(&from[..from.len().min(4)]);
        let v = u32::from_le_bytes(b);
        match index {
            0x1C12 | 0x1C13 | 0x1600 | 0x1A00 | 0x1A01 => {
                if !set {
                    return Err(Abort::State);
                }
                return self.mapping(index, sub, v, from.len());
            }
            0x1000..=0x1FFF => {
                let mut dump = [0; 64];
                return Err(self.read(index, sub, &mut dump).err().unwrap_or(Abort::ReadOnly));
            }
            _ => {}
        }
        let (k, i) = Self::split(index).ok_or(Abort::NoObject)?;
        let a = self.axis.get_mut(k).ok_or(Abort::NoObject)?;
        let still = matches!(a.state, State::Off | State::Ready | State::On | State::Fault);
        let t = &mut a.table;
        let mut word = |place: fn(&mut crate::axis::Table) -> &mut u16, low: u32, high: u32| -> Result<(), Abort> {
            need(2)?;
            if !still {
                Err(Abort::State)
            } else if v < low || v > high {
                Err(Abort::Value)
            } else {
                *place(t) = v as u16;
                Ok(())
            }
        };
        match (i, sub) {
            (0x6040, 0) => {
                need(2)?;
                a.control = v as u16;
                Ok(())
            }
            (0x607A, 0) => {
                need(4)?;
                a.target = v as i32;
                Ok(())
            }
            (0x6060, 0) => need(1).and(if v == 8 { Ok(()) } else { Err(Abort::Value) }),
            (0x60C2, 1) => need(1).and(if v == 4 { Ok(()) } else { Err(Abort::Value) }),
            (0x60C2, 2) => need(1).and(if v == 0xFD { Ok(()) } else { Err(Abort::Value) }),
            (0x2301, 0) => word(|t| &mut t.loop_kind, 1, 2),
            (0x2302, 0) => {
                if v % crate::motor::POLES as u32 != 0 {
                    return Err(Abort::Value);
                }
                let r = word(|t| &mut t.counts, 200, 65_500);
                a.motor.known &= r.is_err(); // the angle of the field was learned with the old number
                r
            }
            (0x2303, 0) => word(|t| &mut t.milliamp, 100, 5600), // `Guards::most` cuts it too
            (0x230D, 0) => word(|t| &mut t.lag, 40, 65_535),
            (0x2403, 0) => word(|t| &mut t.brake, 0, 1),
            (0x2404, 0) => word(|t| &mut t.opens, 0, 1000),
            (0x2405, 0) => word(|t| &mut t.shuts, 0, 1000),
            (0x2510, 0) => word(|t| &mut t.inputs[0], 0, 1),
            (0x2511, 0) => word(|t| &mut t.inputs[1], 0, 0), // these inputs do not exist here
            (0x2512, 0) => word(|t| &mut t.inputs[2], 0, 0),
            (0x2513, 0) => word(|t| &mut t.inputs[3], 0, 0),
            (0x2520, 0) => word(|t| &mut t.output, 4, 4),
            _ => {
                let mut dump = [0; 64];
                Err(self.read(index, sub, &mut dump).err().unwrap_or(Abort::ReadOnly))
            }
        }
    }

    /// The rules of the standard: the number of entries goes to 0 first, then the entries, then the number.
    fn mapping(&mut self, index: u16, sub: u8, v: u32, n: usize) -> Result<(), Abort> {
        let m = &mut self.map;
        if index >= 0x1C00 {
            let w = index as usize - 0x1C12;
            return match (sub, n) {
                (0, 1) => {
                    let most = if w == 0 { 1 } else { 2 };
                    if v > most || (0..v as usize).any(|i| m.sync[w][i] == 0) {
                        return Err(Abort::Value);
                    }
                    m.used[w] = v as u8;
                    Ok(())
                }
                (1..=2, 2) if m.used[w] == 0 => {
                    let good = if w == 0 { sub == 1 && v == 0x1600 } else { v == 0x1A00 || v == 0x1A01 };
                    if !good {
                        return Err(Abort::NoMap);
                    }
                    m.sync[w][sub as usize - 1] = v as u16;
                    Ok(())
                }
                (1..=2, 2) => Err(Abort::State),
                (0..=2, _) => Err(Abort::Length),
                _ => Err(Abort::NoSub),
            };
        }
        let g = PDO.iter().position(|p| *p == index).ok_or(Abort::NoObject)?;
        let way = (g > 0) as usize;
        if (0..m.used[way] as usize).any(|i| m.sync[way][i] == index) {
            return Err(Abort::State);
        }
        match (sub, n) {
            (0, 1) => {
                if v as usize > MOST_ENTRIES {
                    return Err(Abort::MapTooLong);
                }
                if (0..v as usize).any(|i| m.pdo[g][i] == 0) {
                    return Err(Abort::Value);
                }
                m.size[g] = v as u8;
                Ok(())
            }
            (0, _) => Err(Abort::Length),
            (s, 4) if s as usize <= MOST_ENTRIES => {
                if m.size[g] != 0 {
                    return Err(Abort::State);
                }
                let i = (v >> 16) as u16;
                let first = Self::split(i).filter(|(k, _)| *k < AXES).ok_or(Abort::NoMap)?.1;
                let bits = match (way, first) {
                    (0, 0x6040) => 16,
                    (0, 0x607A) => 32,
                    (1, 0x6041 | 0x603F | 0x6077 | 0x6078) => 16,
                    (1, 0x6064 | 0x606C | 0x60F4 | 0x60FD) => 32,
                    _ => return Err(Abort::NoMap),
                };
                if v & 0xFFFF != bits {
                    return Err(Abort::NoMap);
                }
                m.pdo[g][s as usize - 1] = v;
                Ok(())
            }
            (s, _) if s as usize <= MOST_ENTRIES => Err(Abort::Length),
            _ => Err(Abort::NoSub),
        }
    }

    /// Process data from the control program.
    pub fn take(&mut self, data: &[u8]) {
        let map = self.map;
        let mut at = 0;
        for e in map.entries(0) {
            let n = (e & 0xFF) as usize / 8;
            let Some(b) = data.get(at..at + n) else { return };
            let _ = self.write((e >> 16) as u16, (e >> 8) as u8, b, false);
            at += n;
        }
        self.fresh = true;
        self.quiet = 0;
    }

    /// Process data for the control program. Gives the number of bytes.
    pub fn give(&self, data: &mut [u8]) -> usize {
        let mut at = 0;
        for e in self.map.entries(1) {
            let mut b = [0; 64];
            let n = self.read((e >> 16) as u16, (e >> 8) as u8, &mut b).unwrap_or((e & 0xFF) as usize / 8);
            if let Some(to) = data.get_mut(at..at + n) {
                to.copy_from_slice(&b[..n]);
            }
            at += n;
        }
        at
    }
}

fn text(to: &mut [u8], s: &[u8]) -> Result<usize, Abort> {
    to[..s.len()].copy_from_slice(s);
    Ok(s.len())
}
