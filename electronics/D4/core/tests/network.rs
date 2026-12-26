//! The control program and the network chip as small models: do the orders of the real control program arrive, and is nonsense refused?

use std::cell::RefCell;
use std::rc::Rc;

use step_drive::axis::State;
use step_drive::board::{Board, Identity, Inputs};
use step_drive::bus::{Bus, Door, INIT, OP, PREOP, SAFEOP, reason};
use step_drive::lan9252::Wire;

/// The network chip: registers, memory of the EtherCAT part, and its window. Written after the data sheet, not after the driver.
struct Fake {
    mem: Vec<u8>, // 0000h to 1FFFh of the EtherCAT part
    data: u32,
    place: [u32; 2],
    fifo: Vec<u8>,
    events: u32,
    dead: bool,
}

impl Fake {
    fn u32(&self, at: usize) -> u32 {
        u32::from_le_bytes(self.mem[at..at + 4].try_into().unwrap())
    }
    fn range(&self, k: usize) -> (usize, usize) {
        let v = self.u32(0x800 + 8 * k);
        ((v & 0xFFFF) as usize, (v >> 16) as usize)
    }
    /// The board touches the memory from a to b.
    fn touched(&mut self, a: usize, b: usize, write: bool) {
        for k in 0..4 {
            let (at, n) = self.range(k);
            if n == 0 || b <= at || a >= at + n {
                continue;
            }
            assert!(a >= at && b <= (at + n).next_multiple_of(4), "beyond the end of channel {k}");
            if a == at && !write {
                self.events &= !(0x100 << k);
            }
            if b >= at + n && k == 0 {
                self.mem[0x805] &= !8;
            }
            if b >= at + n && k == 1 {
                assert!(self.mem[0x80D] & 8 == 0, "mailbox was still full");
                self.mem[0x80D] |= 8;
            }
        }
    }
    fn direct(&mut self, at: u16) -> u32 {
        match at {
            0x064 => 0x8765_4321,
            0x074 => 1 << 27,
            0x300 => self.data,
            0x304 => 0,
            0x30C => ((self.fifo.len() / 4) as u32) << 8 | 1,
            0x314 => 16 << 8 | 1,
            _ => panic!("read of {at:x}"),
        }
    }
    fn put(&mut self, at: u16, v: u32) {
        match at {
            0x300 => self.data = v,
            0x304 => {
                assert!(v >> 31 == 1);
                let (a, n) = ((v & 0xFFFF) as usize, (v >> 16 & 7) as usize);
                assert!(a < 0x1000 && [1, 2, 4].contains(&n) && a % n == 0);
                if v >> 30 & 1 == 1 {
                    let mut b = [0; 4];
                    b[..n].copy_from_slice(&self.mem[a..a + n]);
                    if a == 0x220 {
                        b = self.events.to_le_bytes();
                    }
                    if a == 0x120 {
                        self.events &= !1;
                    }
                    self.data = u32::from_le_bytes(b);
                } else {
                    let b = self.data.to_le_bytes();
                    self.mem[a..a + n].copy_from_slice(&b[..n]);
                }
            }
            0x308 => self.place[0] = v,
            0x310 => self.place[1] = v,
            0x30C if v >> 31 == 1 => {
                let (a, n) = ((self.place[0] & 0xFFFF) as usize, (self.place[0] >> 16) as usize);
                assert!(a >= 0x1000 && a + n <= 0x2000 && n <= 64);
                self.fifo = self.mem[a..a + n].to_vec();
                self.touched(a, a + n, false);
            }
            0x30C | 0x314 => self.fifo.clear(),
            _ => panic!("write to {at:x}"),
        }
    }
}

#[derive(Clone)]
struct Port(Rc<RefCell<Fake>>);

impl Wire for Port {
    fn swap(&mut self, b: &mut [u8]) {
        let mut f = self.0.borrow_mut();
        let at = u16::from_be_bytes([b[1], b[2]]);
        if f.dead {
            return b[3..].fill(0xFF);
        }
        match (b[0], at) {
            (3, 0) => {
                let n = b.len() - 3;
                b[3..].copy_from_slice(&f.fifo[..n]);
                f.fifo.drain(..n);
            }
            (2, 0x20) => {
                let (a, n) = ((f.place[1] & 0xFFFF) as usize, (f.place[1] >> 16) as usize);
                assert_eq!(n, b.len() - 3);
                f.mem[a..a + n].copy_from_slice(&b[3..]);
                f.touched(a, a + n, true);
            }
            (3, _) => b[3..].copy_from_slice(&f.direct(at).to_le_bytes()),
            (2, _) => f.put(at, u32::from_le_bytes(b[3..].try_into().unwrap())),
            _ => panic!("no such order: {:x}", b[0]),
        }
    }
}

struct Desk(RefCell<Board>);
impl Door for Desk {
    fn open<R>(&self, f: impl FnOnce(&mut Board) -> R) -> R {
        f(&mut self.0.borrow_mut())
    }
}

/// The control program with one drive on the line.
struct Line {
    chip: Port,
    bus: Bus<Port>,
    board: Desk,
    count: u8,
}

const ID: Identity = Identity { vendor: 0, product: 0xD4, revision: 1, serial: 7 };

impl Line {
    fn new() -> Self {
        let mut mem = vec![0; 0x2000];
        mem[0x440] = 1;
        let chip =
            Port(Rc::new(RefCell::new(Fake { mem, data: 0, place: [0; 2], fifo: vec![], events: 0, dead: false })));
        let mut l = Line { bus: Bus::new(chip.clone()), chip, board: Desk(RefCell::new(Board::new(ID))), count: 0 };
        l.channel(0, 0x1000, 128, 0x26);
        l.channel(1, 0x1080, 128, 0x22);
        l.poll();
        l
    }
    fn channel(&mut self, k: usize, at: u16, n: u16, kind: u8) {
        let mut f = self.chip.0.borrow_mut();
        let b = [at as u8, (at >> 8) as u8, n as u8, (n >> 8) as u8, kind, 0, 1, 0];
        f.mem[0x800 + 8 * k..0x808 + 8 * k].copy_from_slice(&b);
    }
    fn poll(&mut self) {
        self.bus.poll(&self.board);
    }
    fn state(&mut self, to: u8) -> (u8, u16) {
        {
            let mut f = self.chip.0.borrow_mut();
            f.mem[0x120] = to;
            f.events |= 1;
        }
        self.poll();
        let f = self.chip.0.borrow();
        (f.mem[0x130], u16::from_le_bytes([f.mem[0x134], f.mem[0x135]]))
    }
    fn post(&mut self, body: &[u8]) {
        let mut f = self.chip.0.borrow_mut();
        assert!(f.mem[0x805] & 8 == 0);
        f.mem[0x1000..0x1000 + body.len()].copy_from_slice(body);
        f.mem[0x805] |= 8;
        f.events |= 0x100;
    }
    fn fetch(&mut self) -> Option<Vec<u8>> {
        let mut f = self.chip.0.borrow_mut();
        if f.mem[0x80D] & 8 == 0 {
            return None;
        }
        f.mem[0x80D] &= !8;
        Some(f.mem[0x1080..0x1100].to_vec())
    }
    fn letter(&mut self, body: [u8; 8]) -> Vec<u8> {
        self.count = self.count % 7 + 1;
        let mut m = vec![10, 0, 0, 0, 0, self.count << 4 | 3, 0, 0x20];
        m.extend(body);
        self.post(&m);
        self.poll();
        self.poll();
        self.fetch().expect("no answer")
    }
    /// Writes an object, gives the reason of a refusal.
    fn write(&mut self, index: u16, sub: u8, v: i64, n: usize) -> Result<(), u32> {
        let i = index.to_le_bytes();
        let d = (v as u32).to_le_bytes();
        let mut data = [0; 4];
        data[..n].copy_from_slice(&d[..n]);
        let a = self.letter([0x23 | (4 - n as u8) << 2, i[0], i[1], sub, data[0], data[1], data[2], data[3]]);
        assert_eq!(a[9..12], [i[0], i[1], sub]);
        match a[8] {
            0x60 => Ok(()),
            0x80 => Err(u32::from_le_bytes(a[12..16].try_into().unwrap())),
            x => panic!("answer {x:x}"),
        }
    }
    fn read(&mut self, index: u16, sub: u8) -> Result<Vec<u8>, u32> {
        let i = index.to_le_bytes();
        let a = self.letter([0x40, i[0], i[1], sub, 0, 0, 0, 0]);
        let four = u32::from_le_bytes(a[12..16].try_into().unwrap());
        match a[8] {
            0x80 => Err(four),
            0x41 => Ok(a[16..16 + four as usize].to_vec()),
            c => Ok(a[12..16 - (c >> 2 & 3) as usize].to_vec()),
        }
    }
    fn setup(&mut self, list: &str) {
        for l in list.lines().filter(|l| !l.starts_with('#')) {
            let w: Vec<_> = l.split(' ').collect();
            let (i, s, v, n) = (
                u16::from_str_radix(w[1], 16).unwrap(),
                w[2].parse().unwrap(),
                w[3].parse().unwrap(),
                w[4].parse().unwrap(),
            );
            self.write(i, s, v, n).unwrap_or_else(|e| panic!("{l}: refused with {e:x}"));
        }
    }
    fn run(&mut self) {
        self.channel(2, 0x1100, 24, 0x64);
        self.channel(3, 0x1400, 48, 0x20);
        {
            let mut f = self.chip.0.borrow_mut();
            f.mem[0x981] = 3;
            f.mem[0x9A0..0x9A4].copy_from_slice(&4_000_000u32.to_le_bytes());
        }
        assert_eq!(self.state(SAFEOP), (SAFEOP, 0));
        assert_eq!(self.state(OP), (OP, 0));
    }
    /// One cycle: control words and targets to the drive, tick of the clock, values back.
    fn cycle(&mut self, out: [(u16, i32); 4]) -> [(u16, i32, u16, u32); 4] {
        {
            let mut f = self.chip.0.borrow_mut();
            for (k, (c, t)) in out.iter().enumerate() {
                f.mem[0x1100 + 6 * k..0x1102 + 6 * k].copy_from_slice(&c.to_le_bytes());
                f.mem[0x1102 + 6 * k..0x1106 + 6 * k].copy_from_slice(&t.to_le_bytes());
            }
            f.events |= 0x400;
        }
        self.poll();
        self.board.open(Board::sync);
        self.poll();
        let f = self.chip.0.borrow();
        std::array::from_fn(|k| {
            let b = &f.mem[0x1400 + 12 * k..0x140C + 12 * k];
            (
                u16::from_le_bytes([b[0], b[1]]),
                i32::from_le_bytes(b[2..6].try_into().unwrap()),
                u16::from_le_bytes([b[6], b[7]]),
                u32::from_le_bytes(b[8..12].try_into().unwrap()),
            )
        })
    }
}

fn lists() -> Vec<String> {
    include_str!("orders.txt").split('#').skip(1).map(|s| format!("#{s}")).collect()
}

/// Lists from design/Control/ethercat.py, written by orders.py. The firmware takes every one of them without a refusal.
#[test]
fn takes_all_orders_of_the_control_program() {
    assert!(lists().len() > 30);
    for text in lists() {
        let mut l = Line::new();
        assert_eq!(l.state(PREOP), (PREOP, 0));
        l.setup(&text);
        // the settings have arrived: what was sent last stands in the object
        for line in text.lines().filter(|x| {
            x.contains(" 2303")
                || x.contains(" 2b03")
                || x.contains(" 3303")
                || x.contains(" 3b03")
                || x.contains("403 ")
        }) {
            let w: Vec<_> = line.split(' ').collect();
            let v = l.read(u16::from_str_radix(w[1], 16).unwrap(), 0).unwrap();
            assert_eq!(u16::from_le_bytes([v[0], v[1]]).to_string(), w[3], "{line}");
        }
        // the way of the library SOEM to find the length of the process data
        for (sm, bits) in [(0x1C12u16, 192), (0x1C13, 384)] {
            let mut sum = 0;
            for i in 1..=l.read(sm, 0).unwrap()[0] {
                let g = l.read(sm, i).unwrap();
                let g = u16::from_le_bytes([g[0], g[1]]);
                for k in 1..=l.read(g, 0).unwrap()[0] {
                    sum += l.read(g, k).unwrap()[0] as u32;
                }
            }
            assert_eq!(sum, bits);
        }
        assert_eq!((1..=4).map(|k| l.read(0x1C00, k).unwrap()[0]).collect::<Vec<_>>(), [1, 2, 3, 4]);
        l.run();
    }
}

#[test]
fn values_travel_both_ways() {
    let mut l = Line::new();
    l.state(PREOP);
    l.setup(&lists()[0]);
    l.run();
    l.board.open(|b| {
        for _ in 0..50 {
            b.fast(Inputs {
                bus: 48.0,
                count: [5, -6, 70_000, i32::MIN],
                home: [24.0, 0.0, 0.0, 24.0],
                ..Default::default()
            });
        }
    });
    let a = l.cycle([(6, 5), (6, -6), (0, 0), (0x86, 0)]);
    assert_eq!(a.map(|x| x.1), [5, -6, 70_000, i32::MIN]);
    assert_eq!(a.map(|x| x.3), [4, 0, 0, 4]); // home switch is bit 2
    assert_eq!(a.map(|x| x.0 & 0x6F), [0x40; 4]);
    l.board.open(|b| b.fast(Inputs { bus: 48.0, ..Default::default() }));
    let a = l.cycle([(6, 5), (6, -6), (0, 0), (0x86, 0)]);
    assert_eq!(a.map(|x| x.0 & 0x6F), [0x21, 0x21, 0x40, 0x21]);
    assert_eq!(l.board.open(|b| [b.axis[0].target, b.axis[1].target]), [5, -6]);
}

#[test]
fn dead_line_stops_the_motors() {
    let mut l = Line::new();
    l.state(PREOP);
    l.setup(&lists()[0]);
    l.run();
    l.cycle([(6, 0); 4]);
    l.board.open(|b| {
        b.volts = true;
        b.axis[1].state = State::Enabled;
        b.axis[2].state = State::Starting;
    });
    l.chip.0.borrow_mut().mem[0x440] = 0; // the watchdog of the network chip has run down
    l.poll();
    assert_eq!((l.bus.state, l.bus.code), (SAFEOP, reason::WATCHDOG));
    l.board.open(|b| assert_eq!([b.axis[1].state, b.axis[2].state], [State::Closing, State::Fault]));
    // only after the control program has seen the error it goes on
    l.chip.0.borrow_mut().mem[0x440] = 1;
    assert_eq!(l.state(OP), (SAFEOP | 0x10, reason::WATCHDOG));
    assert_eq!(l.state(OP | 0x10), (OP, 0));
    // the network chip does not answer any more
    l.board.open(|b| b.axis[0].state = State::Enabled);
    l.chip.0.borrow_mut().dead = true;
    l.poll();
    assert_eq!(l.bus.state, INIT);
    l.board.open(|b| assert_eq!(b.axis[0].state, State::Closing));
}

/// The board notices a dead line even if the network chip says nothing.
#[test]
fn silence_stops_the_motors() {
    let mut b = Board::default();
    b.take(&[0; 24]);
    b.axis[0].state = State::Enabled;
    let i = Inputs { bus: 48.0, ..Default::default() };
    for _ in 0..step_drive::RATE / 10 - 2 {
        b.axis[0].control = 15;
        b.fast(i);
        b.axis[0].motor.trouble = None;
        assert_eq!(b.axis[0].state, State::Enabled);
    }
    b.fast(i);
    b.fast(i);
    assert_eq!(b.axis[0].state, State::Closing);
}

#[test]
fn nonsense_is_refused() {
    let mut l = Line::new();
    assert_eq!(l.state(SAFEOP), (INIT | 0x10, reason::NOT_ALLOWED));
    assert_eq!(l.state(0x13), (INIT | 0x10, reason::NO_BOOT));
    assert_eq!(l.state(PREOP | 0x10), (PREOP, 0));
    // process data with a wrong length
    l.channel(2, 0x1100, 20, 0x64);
    l.channel(3, 0x1400, 48, 0x20);
    assert_eq!(l.state(SAFEOP), (PREOP | 0x10, reason::OUTPUTS));
    l.channel(2, 0x1100, 24, 0x64);
    l.channel(3, 0x1400, 44, 0x20);
    assert_eq!(l.state(SAFEOP | 0x10), (PREOP | 0x10, reason::INPUTS));
    assert_eq!(l.state(PREOP | 0x10), (PREOP, 0));
    // objects
    assert_eq!(l.write(0x6060, 0, 1, 1), Err(0x0609_0030)); // only mode 8
    assert_eq!(l.write(0x6060, 0, 8, 2), Err(0x0607_0010));
    assert_eq!(l.write(0x6041, 0, 0, 2), Err(0x0601_0002));
    assert_eq!(l.write(0x5000, 0, 0, 2), Err(0x0602_0000));
    assert_eq!(l.write(0x8060, 0, 8, 1), Err(0x0602_0000)); // there is no fifth motor
    assert_eq!(l.write(0x2303, 0, 9000, 2), Err(0x0609_0030)); // 9 A
    assert_eq!(l.write(0x1600, 1, 0x6040_0010, 4), Err(0x0800_0022)); // still in use
    l.write(0x1C12, 0, 0, 1).unwrap();
    l.write(0x1600, 0, 0, 1).unwrap();
    assert_eq!(l.write(0x1600, 1, 0x6041_0010, 4), Err(0x0604_0041)); // a value of the drive cannot be an order
    assert_eq!(l.write(0x1600, 0, 13, 1), Err(0x0604_0042));
    assert_eq!(l.read(0x1018, 2), Ok(vec![0xD4, 0, 0, 0]));
    assert_eq!(l.read(0x1018, 9), Err(0x0609_0011));
    assert_eq!(l.read(0x1008, 0).unwrap(), b"Assembler step drive D4");
    // a letter for a service that is not there, a letter that is too short
    l.post(&[10, 0, 0, 0, 0, 0x14, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    l.poll();
    l.poll();
    assert_eq!(l.fetch().unwrap()[5..10], [l.bus_count(), 1, 0, 2, 0]);
    l.post(&[2, 0, 0, 0, 0, 0x23, 0, 0x20]);
    l.poll();
    l.poll();
    assert_eq!(l.fetch().unwrap()[8], 6);
}

impl Line {
    fn bus_count(&self) -> u8 {
        self.chip.0.borrow().mem[0x1085] & 0xF0
    }
}

/// The control program lost the answer and turns the bit for "again".
#[test]
fn answer_is_repeated() {
    let mut l = Line::new();
    l.state(PREOP);
    let first = l.letter([0x40, 0x18, 0x10, 2, 0, 0, 0, 0]);
    l.chip.0.borrow_mut().mem[0x80E] |= 2;
    l.poll();
    assert_eq!(l.chip.0.borrow().mem[0x80F] & 2, 2);
    assert_eq!(l.fetch().unwrap(), first);
    l.poll();
    assert_eq!(l.fetch(), None);
}
