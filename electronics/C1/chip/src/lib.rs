//! Registers of the STM32G070CB on the calibrator card C1. Never run on a chip.
//!
//! | Pin | What |
//! |---|---|
//! | PA0, PA3, PB11 | nest, feed, general output: each divided by 11 |
//! | PA1 | contact 3 of the nest, divided by 22 |
//! | PA2 | wire CAL, open drain, USART2 on one wire |
//! | PA5, PA6, PA7 | clock, in, out of the two converters ADS1220 |
//! | PA4, PB2 | converter of the reference cells: choose, ready |
//! | PB1, PB10 | converter of the nest: choose, ready |
//! | PC6, PC7, PB0 | glass scale A, B and Z: timer 3 |
//! | PB12, PB13 | nest gets 24 V, nest gets 5 V |
//! | PB14 | general output |
//! | PB8, PB9 | inputs X1 and X2 |
//! | PB15, PA8 | lamps |
//! | PA9, PA10, PA12 | RS485, as on R1 |
#![no_std]

pub mod gauge;

use core::cell::UnsafeCell;
use core::ptr::{read_volatile, write_volatile};

use c1_core::card::{Card, Constants, Do, Got, Seen};
pub use r1_chip::{CLOCK, Peripherals, Serial, alive, clock, clocks, watchdog};
use sense::{FRAME, Frame};

const BAUD: u32 = 57_600;

fn two(old: u32, pins: &[(u8, u32)]) -> u32 {
    pins.iter().fold(old, |v, (pin, m)| v & !(3 << (2 * pin)) | m << (2 * pin))
}

fn four(old: u32, pins: &[(u8, u32)]) -> u32 {
    pins.iter().fold(old, |v, (pin, m)| v & !(15 << (4 * (pin & 7))) | m << (4 * (pin & 7)))
}

/// After [`clocks`]. Everything that switches something stays off.
pub fn pins(p: &Peripherals) {
    p.RCC.ahbenr().modify(|_, w| w.dma1en().set_bit());
    p.RCC.apbenr1().modify(|_, w| w.usart2en().set_bit());
    p.GPIOA.bsrr().write(|w| w.bs4().set_bit());
    p.GPIOB.bsrr().write(|w| w.bs1().set_bit());
    p.GPIOA.otyper().modify(|_, w| w.ot2().set_bit());
    // 0: SPI1, 1: USART1, USART2 and TIM3
    p.GPIOA.afrl().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(2, 1), (5, 0), (6, 0), (7, 0)])) });
    p.GPIOA.afrh().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(9, 1), (10, 1), (12, 1)])) });
    p.GPIOB.afrl().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(0, 1)])) });
    p.GPIOC.afrl().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(6, 1), (7, 1)])) });
    p.GPIOA.pupdr().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(10, 1)])) });
    let a = [(0, 3), (1, 3), (2, 2), (3, 3), (4, 1), (5, 2), (6, 2), (7, 2), (8, 1), (9, 2), (10, 2), (12, 2)];
    p.GPIOA.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &a)) });
    let b = [(0, 2), (1, 1), (2, 0), (8, 0), (9, 0), (10, 0), (11, 3), (12, 1), (13, 1), (14, 1), (15, 1)];
    p.GPIOB.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &b)) });
    p.GPIOC.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(6, 2), (7, 2)])) });
}

pub fn switch(p: &Peripherals, d: &Do) {
    let bit = |on: bool, i: u32| if on { 1 << i } else { 1 << (i + 16) };
    p.GPIOB.bsrr().write(|w| unsafe { w.bits(bit(d.nest == 2, 12) | bit(d.nest == 1, 13) | bit(d.output, 14)) });
}

pub fn lamps(p: &Peripherals, system: bool, work: bool) {
    p.GPIOB.bsrr().write(|w| if system { w.bs15().set_bit() } else { w.br15().set_bit() });
    p.GPIOA.bsrr().write(|w| if work { w.bs8().set_bit() } else { w.br8().set_bit() });
}

/// The glass scale: timer 3 counts all four edges of A and B up and down, and writes its count down at the mark Z.
pub struct Scale {
    last: u16,
    count: i32,
}

impl Scale {
    pub fn new(p: &Peripherals) -> Scale {
        let t = &p.TIM3;
        t.arr().write(|w| unsafe { w.bits(0xFFFF) });
        // inputs 1 and 2 with a filter of 8 clocks: 0.13 us. At 200 mm/s an edge comes every 5 us
        t.ccmr1_input().write(|w| unsafe { w.bits(1 | 3 << 4 | 1 << 8 | 3 << 12) });
        t.ccmr2_input().write(|w| unsafe { w.bits(1 | 3 << 4) });
        t.ccer().write(|w| unsafe { w.bits(1 << 8) });
        t.smcr().write(|w| unsafe { w.bits(3) }); // encoder, both inputs
        t.cr1().modify(|_, w| w.cen().set_bit());
        Scale { last: 0, count: 0 }
    }

    /// Call it at least every 100 ms. Gives the count, and that at the last mark if one has passed since.
    pub fn read(&mut self, p: &Peripherals) -> (i32, Option<i32>) {
        let t = &p.TIM3;
        let seen = t.sr().read().bits() & 1 << 3 != 0;
        let at = t.ccr3().read().bits() as u16; // reading clears the flag
        let now = t.cnt().read().bits() as u16;
        self.count = self.count.wrapping_add(i32::from(now.wrapping_sub(self.last) as i16));
        self.last = now;
        (self.count, seen.then(|| self.count.wrapping_sub(i32::from(now.wrapping_sub(at) as i16))))
    }
}

/// Converter of the processor: slow voltages that need no accuracy.
pub struct Look;

impl Look {
    pub fn new(p: &Peripherals) -> Look {
        let a = &p.ADC;
        a.cr().modify(|_, w| w.advregen().set_bit());
        cortex_m::asm::delay(CLOCK / 1_000_000 * 30);
        a.cfgr2().modify(|_, w| unsafe { w.ckmode().bits(2) }); // 16 MHz
        a.cr().modify(|_, w| w.adcal().set_bit());
        while a.cr().read().adcal().bit_is_set() {}
        cortex_m::asm::delay(100);
        a.isr().write(|w| w.adrdy().clear_bit_by_one());
        a.cr().modify(|_, w| w.aden().set_bit());
        while a.isr().read().adrdy().bit_is_clear() {}
        a.ccr().modify(|_, w| w.vrefen().set_bit().tsen().set_bit());
        a.smpr().modify(|_, w| unsafe { w.smp1().bits(6) }); // 79.5 clocks: 5 us
        cortex_m::asm::delay(CLOCK / 1_000_000 * 120);
        Look
    }

    fn read(&self, p: &Peripherals, input: u8) -> u32 {
        let a = &p.ADC;
        a.isr().write(|w| unsafe { w.bits(1 << 13) }); // CCRDY
        a.chselr0().write(|w| unsafe { w.bits(1 << input) });
        while a.isr().read().bits() & 1 << 13 == 0 {}
        a.cr().modify(|_, w| w.adstart().set_bit());
        while a.isr().read().eoc().bit_is_clear() {}
        a.dr().read().bits() & 0xFFFF
    }

    /// Supply of the chip in mV, from its reference, which ST has measured at 3.0 V (DS12766, table 5).
    pub fn supply(&self, p: &Peripherals) -> u32 {
        let made = u32::from(unsafe { read_volatile(0x1FFF_75AA as *const u16) });
        3000 * made / self.read(p, 13).max(1)
    }

    /// Everything that the card wants to see every millisecond. Takes 40 us.
    pub fn seen(&self, p: &Peripherals, now: u32, scale: &mut Scale) -> Seen {
        let supply = self.supply(p);
        let mv = |input: u8, times: u32| self.read(p, input) * supply / 4095 * times;
        let made = i32::from(unsafe { read_volatile(0x1FFF_75A8 as *const u16) });
        let warm = (self.read(p, 12) * supply / 3000) as i32 - made;
        let b = p.GPIOB.idr().read().bits();
        let (count, mark) = scale.read(p);
        Seen {
            now,
            count,
            mark,
            nest: mv(0, 11),
            out: mv(1, 22),
            feed: mv(3, 11),
            power: mv(15, 11),
            x1: b >> 8 & 1 == 1,
            x2: b >> 9 & 1 == 1,
            wire: p.GPIOA.idr().read().bits() >> 2 & 1 == 1,
            warm: (300 + warm * 30_000 / (4095 * 25 / 10)) as i16, // 2.5 mV for 1 °C
        }
    }
}

/// The two converters ADS1220 (TI SBAS501): one conversion after the other, each time with another input.
pub struct Converters {
    /// rounds of both
    turn: [u8; 2],
    /// what is being converted: number of the bridge, or place in the round of the nest
    now: [usize; 2],
}

/// Contact 3, shunt, contact 3, loop: inputs, gain and "without amplifier" for register 0.
const ROUND: [u8; 4] = [0x01, 0x35, 0x01, 0x41];

impl Converters {
    /// 4 MHz, eight bits, highest first. Data change with the rising edge and are taken at the falling one: mode 1.
    fn speak(p: &Peripherals) {
        p.SPI1.cr2().write(|w| unsafe { w.ds().bits(7).frxth().set_bit() });
        p.SPI1.cr1().write(|w| unsafe {
            w.cpha().set_bit().mstr().set_bit().br().bits(3).ssm().set_bit().ssi().set_bit().spe().set_bit()
        });
    }

    pub fn new(p: &Peripherals) -> Converters {
        Converters::speak(p);
        for i in 0..2 {
            Converters::talk(p, i, &mut [0x06]); // reset, then 50 us of rest
            cortex_m::asm::delay(CLOCK / 1_000_000 * 60);
            // registers 1 and 2: 330 conversions a second, one at a time; reference at REFP0 and REFN0
            Converters::talk(p, i, &mut [0x45, 0x80, 0x40]);
        }
        let mut c = Converters { turn: [0; 2], now: [0; 2] };
        c.start(p, 0, 0);
        c.start(p, 1, 0);
        c
    }

    fn talk(p: &Peripherals, i: usize, b: &mut [u8]) {
        let choose = |on: bool| match (i, on) {
            (0, true) => p.GPIOA.bsrr().write(|w| w.br4().set_bit()),
            (0, false) => p.GPIOA.bsrr().write(|w| w.bs4().set_bit()),
            (_, true) => p.GPIOB.bsrr().write(|w| w.br1().set_bit()),
            (_, false) => p.GPIOB.bsrr().write(|w| w.bs1().set_bit()),
        };
        choose(true);
        cortex_m::asm::delay(8);
        for x in b {
            while p.SPI1.sr().read().txe().bit_is_clear() {}
            unsafe { write_volatile(p.SPI1.dr().as_ptr() as *mut u8, *x) };
            while p.SPI1.sr().read().rxne().bit_is_clear() {}
            *x = unsafe { read_volatile(p.SPI1.dr().as_ptr() as *const u8) };
        }
        while p.SPI1.sr().read().bsy().bit_is_set() {}
        cortex_m::asm::delay(8);
        choose(false);
        cortex_m::asm::delay(8);
    }

    /// Chooses the input and starts one conversion.
    fn start(&mut self, p: &Peripherals, i: usize, cell: usize) {
        self.turn[i] = self.turn[i].wrapping_add(1);
        let inputs = if i == 0 {
            // every tenth conversion is for the other bridge. Gain 128
            self.now[0] = if self.turn[0] % 10 == 0 { 1 - cell } else { cell };
            [0x0E, 0x5E][self.now[0]]
        } else {
            self.now[1] = usize::from(self.turn[1] % 4);
            ROUND[self.now[1]]
        };
        Converters::talk(p, i, &mut [0x40, inputs, 0x08]);
    }

    /// Call it often. Hands over what is ready and starts the next one.
    pub fn work(&mut self, p: &Peripherals, card: &mut Card) {
        let b = p.GPIOB.idr().read().bits();
        for (i, pin) in [(0, 2), (1, 10)] {
            if b >> pin & 1 == 1 {
                continue; // low when ready
            }
            let mut d = [0; 3];
            Converters::talk(p, i, &mut d);
            let code = i32::from_be_bytes([d[0], d[1], d[2], 0]) >> 8;
            card.converted(match (i, self.now[i]) {
                (0, cell) => Got::Cell(cell, code),
                (_, 1) => Got::Shunt(code),
                (_, 3) => Got::Ring(-code), // measured from contact 2 to contact 5
                _ => Got::Out(code),
            });
            self.start(p, i, card.want.cell);
        }
    }
}

/// Memory that the DMA writes and the program reads behind it.
struct Shared<T>(UnsafeCell<T>);
unsafe impl<T> Sync for Shared<T> {}
const EARS: usize = 64;
static HEARD: Shared<[u8; EARS]> = Shared(UnsafeCell::new([0; EARS]));

/// The wire CAL. It sends while the rest of the program goes on.
pub struct Wire {
    at: usize,
    out: [u8; FRAME],
    n: usize,
    sent: usize,
}

impl Wire {
    pub fn new(p: &Peripherals) -> Wire {
        let s = &p.USART2;
        s.brr().write(|w| unsafe { w.bits((CLOCK + BAUD / 2) / BAUD) });
        s.cr3().modify(|_, w| w.hdsel().set_bit().dmar().set_bit().ovrdis().set_bit());
        s.cr1().modify(|_, w| w.te().set_bit().re().set_bit().ue().set_bit());
        p.DMAMUX.ccr(1).write(|w| unsafe { w.bits(52) }); // USART2_RX
        let d = p.DMA1.ch2();
        d.par().write(|w| unsafe { w.bits(s.rdr().as_ptr() as u32) });
        d.mar().write(|w| unsafe { w.bits(HEARD.0.get() as u32) });
        d.ndtr().write(|w| unsafe { w.bits(EARS as u32) });
        d.cr().write(|w| unsafe { w.bits(1 << 7 | 1 << 5 | 1) }); // bytes, memory goes on, round and round
        Wire { at: 0, out: [0; FRAME], n: 0, sent: 0 }
    }

    /// What the DMA has written since the start, for the test stand: 64 bytes, then it begins again.
    pub fn memory() -> [u8; EARS] {
        unsafe { read_volatile(HEARD.0.get()) }
    }

    fn head(p: &Peripherals) -> usize {
        (EARS - p.DMA1.ch2().ndtr().read().bits() as usize) % EARS
    }

    pub fn say(&mut self, p: &Peripherals, f: &Frame) {
        self.n = f.send(&mut self.out);
        self.sent = 0;
        p.USART2.cr1().modify(|_, w| w.re().clear_bit()); // or it would hear itself
        p.USART2.icr().write(|w| w.tccf().clear_bit_by_one());
    }

    /// Call it often: sends the next byte, or hands over what came.
    pub fn work(&mut self, p: &Peripherals, mut heard: impl FnMut(u8)) {
        let s = &p.USART2;
        if self.n > 0 {
            if self.sent < self.n {
                if s.isr().read().txe().bit_is_set() {
                    let b = u32::from(self.out[self.sent]);
                    s.tdr().write(|w| unsafe { w.bits(b) });
                    self.sent += 1;
                }
            } else if s.isr().read().tc().bit_is_set() {
                self.n = 0;
                self.at = Wire::head(p);
                s.cr1().modify(|_, w| w.re().set_bit());
            }
            return;
        }
        let head = Wire::head(p);
        while self.at != head {
            heard(unsafe { read_volatile((HEARD.0.get() as *const u8).add(self.at)) });
            self.at = (self.at + 1) % EARS;
        }
    }
}

/// The constants in the last page of the program memory.
pub mod store {
    use super::*;

    const PAGE: u32 = 63;
    pub const AT: u32 = 0x0800_0000 + PAGE * 2048;
    const LEN: usize = 12;
    const MARK: u32 = 0x4331_4331;

    fn sum(mark: u32, w: &[u32]) -> u32 {
        w.iter().fold(mark, |s, v| s.rotate_left(5) ^ v)
    }

    /// N numbers, the last one is their check number. Each program has a `mark` of its own, so it never takes the constants of another one.
    pub(crate) fn numbers<const N: usize>(mark: u32) -> Option<[u32; N]> {
        let w: [u32; N] = core::array::from_fn(|k| unsafe { read_volatile((AT + 4 * k as u32) as *const u32) });
        (sum(mark, &w[..N - 1]) == w[N - 1]).then_some(w)
    }

    pub fn read() -> Option<Constants> {
        let w = numbers::<LEN>(MARK)?;
        let v = w.map(|x| x as i32);
        Some(Constants {
            cell: [(v[0], v[1]), (v[2], v[3])],
            out: (v[4], v[5]),
            ring: (v[6], v[7]),
            bridge: [v[8], v[9]],
            address: w[10] as u16,
        })
    }

    pub fn write(p: &Peripherals, c: &Constants) {
        let [a, b] = c.cell;
        let v = [a.0, a.1, b.0, b.1, c.out.0, c.out.1, c.ring.0, c.ring.1, c.bridge[0], c.bridge[1], c.address.into()];
        let mut w = [0u32; LEN];
        w.iter_mut().zip(v).for_each(|(w, v)| *w = v as u32);
        keep(p, MARK, w);
    }

    /// N has to be even. Takes about 25 ms. The processor stands still meanwhile, the timers go on.
    pub(crate) fn keep<const N: usize>(p: &Peripherals, mark: u32, mut w: [u32; N]) {
        const { assert!(N % 2 == 0) };
        w[N - 1] = sum(mark, &w[..N - 1]);
        let f = &p.FLASH;
        f.keyr().write(|x| unsafe { x.bits(0x4567_0123) });
        f.keyr().write(|x| unsafe { x.bits(0xCDEF_89AB) });
        // busy, and busy with the settings (ST RM0454, 3.7.4)
        let wait = || while f.sr().read().bits() & (1 << 16 | 1 << 18) != 0 {};
        wait();
        f.cr().modify(|_, x| unsafe { x.per().set_bit().pnb().bits(PAGE as u16) });
        f.cr().modify(|_, x| x.strt().set_bit());
        wait();
        f.cr().modify(|_, x| x.per().clear_bit().pg().set_bit());
        for (i, two) in w.chunks(2).enumerate() {
            let at = (AT + 8 * i as u32) as *mut u32;
            unsafe {
                write_volatile(at, two[0]);
                write_volatile(at.add(1), two[1]);
            }
            wait();
        }
        f.cr().modify(|_, x| x.pg().clear_bit().lock().set_bit());
    }
}

/// Values that the test stand reads over SWD. They lie at the start of the memory, which memory.x keeps free. loader.json has the same places.
pub mod stand {
    use super::*;

    /// 1 when a program runs and, on the test stand, when its measurements are done.
    pub const READY: usize = 0;
    pub const SUPPLY: usize = 1; // mV
    pub const FEED: usize = 2; // mV
    pub const NEST_5: usize = 3; // mV
    pub const NEST_24: usize = 4; // mV
    pub const OUT: usize = 5; // uV at contact 3 with the nest at 5 V
    pub const RING: usize = 6; // nA at contact 5 with the nest at 24 V
    pub const SHUNT: usize = 7; // 10 uA with the nest at 24 V
    pub const BRIDGE_1: usize = 8; // nV/V
    pub const BRIDGE_2: usize = 9; // nV/V
    pub const INPUTS: usize = 10; // bits, 63 when all is right
    pub const ECHO: usize = 11; // bytes that the wire CAL hears of itself
    pub const LINE: usize = 12; // bytes that the RS485 line hears of itself
    pub const FAULTS: usize = 13;
    pub const COUNT: usize = 14;

    const AT: *mut u32 = 0x2000_0000 as *mut u32;

    pub fn put(place: usize, v: u32) {
        assert!(place < COUNT);
        unsafe { write_volatile(AT.add(place), v) };
    }

    pub fn clear() {
        (0..COUNT).for_each(|i| put(i, 0));
    }
}
