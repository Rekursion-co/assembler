//! Registers of the STM32G070CB on R1. Never run on a chip.
//!
//! | Pin | What |
//! |---|---|
//! | PB2, PB1, PB0, PA7 to PA1 | AI1 to AI10, half the voltage of the plug |
//! | PA0 | vacuum sensor |
//! | PB12, PB11, PB10 | 24 V that stays on, 24 V that a stop cuts, 12 V: each divided by 11 |
//! | PA8, PC6, PC7, PA11, PB14, PB15 | AO1 to AO6: timers 1, 3 and 15 |
//! | PF1, PF0, PC15, PC14 | shunts of AI7 to AI10 |
//! | PA9, PA10, PA12 | RS485: send, receive, driver on |
//! | PB3, PB4, PB5, PA15, PD0 | shift registers: clock, in, out, latch, outputs on when low |
//! | PB13 | 12 V converter on |
//! | PD1, PD2 | lamps SYS and BUS |
#![no_std]

use core::ptr::{read_volatile, write_volatile};

use r1_core::analog::{self, TICKS, Trim};
use r1_core::board::Sample;
use r1_core::setup::{Setup, WORDS};
use r1_core::{ANALOG, CURRENTS};
pub use stm32g0::stm32g070::{self as chip, Peripherals};

/// Clock of the processor and of all timers.
pub const CLOCK: u32 = 64_000_000;
pub const BAUD: u32 = 115_200;
/// A pause of 1.75 ms ends a frame at this speed (Modbus over serial line 2.5.1.1), counted in bits.
const PAUSE: u32 = BAUD * 175 / 100_000;

/// Inputs of the converter in the order of their numbers. Channel 13 is the reference of the chip.
const CHANNELS: [u8; 15] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 16];
/// Place in [`CHANNELS`] of AI1 to AI10.
const AI: [usize; ANALOG] = [10, 9, 8, 7, 6, 5, 4, 3, 2, 1];
const VACUUM: usize = 0;
const V12: usize = 11;
const REFERENCE: usize = 12;
const S24: usize = 13;
const L24: usize = 14;

pub fn clocks(p: &Peripherals) {
    p.FLASH.acr().modify(|_, w| unsafe { w.latency().bits(2).prften().set_bit().icen().set_bit() });
    while p.FLASH.acr().read().latency().bits() != 2 {}
    // 16 MHz x 8 / 2 = 64 MHz
    p.RCC
        .pllcfgr()
        .write(|w| unsafe { w.pllsrc().bits(2).pllm().bits(0).plln().bits(8).pllr().bits(1).pllren().set_bit() });
    p.RCC.cr().modify(|_, w| w.pllon().set_bit());
    while p.RCC.cr().read().pllrdy().bit_is_clear() {}
    p.RCC.cfgr().modify(|_, w| unsafe { w.sw().bits(2) });
    while p.RCC.cfgr().read().sws().bits() != 2 {}
    // the ports A, B, C, D and F
    p.RCC.iopenr().modify(|_, w| unsafe { w.bits(0b10_1111) });
    p.RCC.apbenr1().modify(|_, w| w.tim3en().set_bit().pwren().set_bit());
    p.RCC.apbenr2().modify(|_, w| {
        w.tim1en().set_bit().tim15en().set_bit().spi1en().set_bit().usart1en().set_bit().adcen().set_bit()
    });
}

/// Mode of a pin in a register with two bits for each: 0 in, 1 out, 2 other function, 3 analog.
fn two(old: u32, pins: &[(u8, u32)]) -> u32 {
    pins.iter().fold(old, |v, (pin, m)| v & !(3 << (2 * pin)) | m << (2 * pin))
}

fn four(old: u32, pins: &[(u8, u32)]) -> u32 {
    pins.iter().fold(old, |v, (pin, m)| v & !(15 << (4 * (pin & 7))) | m << (4 * (pin & 7)))
}

pub fn pins(p: &Peripherals) {
    // the outputs of the registers stay off and the latch rests high, before any pin becomes an output
    p.GPIOD.bsrr().write(|w| w.bs0().set_bit());
    p.GPIOA.bsrr().write(|w| w.bs15().set_bit());
    p.GPIOA.afrh().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(8, 2), (9, 1), (10, 1), (11, 2), (12, 1)])) });
    p.GPIOB.afrl().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(3, 0), (4, 0), (5, 0)])) });
    p.GPIOB.afrh().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(14, 5), (15, 5)])) });
    p.GPIOC.afrl().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(6, 1), (7, 1)])) });
    p.GPIOA.pupdr().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(10, 1)])) });
    p.GPIOA.moder().modify(|r, w| unsafe {
        w.bits(two(
            r.bits(),
            &[
                (0, 3),
                (1, 3),
                (2, 3),
                (3, 3),
                (4, 3),
                (5, 3),
                (6, 3),
                (7, 3),
                (8, 2),
                (9, 2),
                (10, 2),
                (11, 2),
                (12, 2),
                (15, 1),
            ],
        ))
    });
    p.GPIOB.moder().modify(|r, w| unsafe {
        w.bits(two(
            r.bits(),
            &[(0, 3), (1, 3), (2, 3), (3, 2), (4, 2), (5, 2), (10, 3), (11, 3), (12, 3), (13, 1), (14, 2), (15, 2)],
        ))
    });
    p.GPIOC.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(6, 2), (7, 2), (14, 1), (15, 1)])) });
    p.GPIOD.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(0, 1), (1, 1), (2, 1)])) });
    p.GPIOF.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(0, 1), (1, 1)])) });
}

/// Timers 1, 3 and 15 give 15.6 kHz with 4096 steps on the pins of the current outputs.
pub fn timers(p: &Peripherals) {
    macro_rules! two_channels {
        ($t:expr) => {{
            $t.psc().write(|w| unsafe { w.bits(0) });
            $t.arr().write(|w| unsafe { w.bits(TICKS - 1) });
        }};
    }
    two_channels!(p.TIM1);
    two_channels!(p.TIM3);
    two_channels!(p.TIM15);
    // mode 6: high while the counter is below the value. The value is taken over at the start of a round
    p.TIM1.ccmr1_output().modify(|_, w| unsafe { w.oc1m().bits(6).oc1pe().set_bit() });
    p.TIM1.ccmr2_output().modify(|_, w| unsafe { w.oc4m().bits(6).oc4pe().set_bit() });
    p.TIM1.ccer().modify(|_, w| w.cc1e().set_bit().cc4e().set_bit());
    p.TIM1.bdtr().modify(|_, w| w.moe().set_bit());
    p.TIM1.cr1().modify(|_, w| w.cen().set_bit());
    p.TIM3.ccmr1_output().modify(|_, w| unsafe { w.oc1m().bits(6).oc1pe().set_bit().oc2m().bits(6).oc2pe().set_bit() });
    p.TIM3.ccer().modify(|_, w| w.cc1e().set_bit().cc2e().set_bit());
    p.TIM3.cr1().modify(|_, w| w.cen().set_bit());
    p.TIM15
        .ccmr1_output()
        .modify(|_, w| unsafe { w.oc1m().bits(6).oc1pe().set_bit().oc2m().bits(6).oc2pe().set_bit() });
    p.TIM15.ccer().modify(|_, w| w.cc1e().set_bit().cc2e().set_bit());
    p.TIM15.bdtr().modify(|_, w| w.moe().set_bit());
    p.TIM15.cr1().modify(|_, w| w.cen().set_bit());
}

pub fn currents(p: &Peripherals, ua: &[u16; CURRENTS], supply: u32) {
    let t = ua.map(|x| u32::from(analog::ticks(u32::from(x), supply)));
    unsafe {
        p.TIM1.ccr1().write(|w| w.bits(t[0]));
        p.TIM3.ccr1().write(|w| w.bits(t[1]));
        p.TIM3.ccr2().write(|w| w.bits(t[2]));
        p.TIM1.ccr4().write(|w| w.bits(t[3]));
        p.TIM15.ccr1().write(|w| w.bits(t[4]));
        p.TIM15.ccr2().write(|w| w.bits(t[5]));
    }
}

pub fn shunts(p: &Peripherals, on: u16) {
    let bit = |i: u16| on >> i & 1 == 1;
    p.GPIOF.bsrr().write(|w| {
        let w = if bit(6) { w.bs1().set_bit() } else { w.br1().set_bit() };
        if bit(7) { w.bs0().set_bit() } else { w.br0().set_bit() }
    });
    p.GPIOC.bsrr().write(|w| {
        let w = if bit(8) { w.bs15().set_bit() } else { w.br15().set_bit() };
        if bit(9) { w.bs14().set_bit() } else { w.br14().set_bit() }
    });
}

pub fn converter_12v(p: &Peripherals, on: bool) {
    p.GPIOB.bsrr().write(|w| if on { w.bs13().set_bit() } else { w.br13().set_bit() });
}

pub fn lamps(p: &Peripherals, system: bool, bus: bool) {
    p.GPIOD.bsrr().write(|w| {
        let w = if system { w.bs1().set_bit() } else { w.br1().set_bit() };
        if bus { w.bs2().set_bit() } else { w.br2().set_bit() }
    });
}

/// The shift registers: 32 inputs and 16 lines of the bridges in one exchange of 8 us.
pub struct Registers;

impl Registers {
    pub fn new(p: &Peripherals) -> Registers {
        // 4 MHz, eight bits, highest first, taken at the rising edge
        p.SPI1.cr2().write(|w| unsafe { w.ds().bits(7).frxth().set_bit() });
        p.SPI1
            .cr1()
            .write(|w| unsafe { w.mstr().set_bit().br().bits(3).ssm().set_bit().ssi().set_bit().spe().set_bit() });
        Registers
    }

    /// Reads the inputs and hands over the lines of the bridges. They take effect at once.
    pub fn exchange(&mut self, p: &Peripherals, bridges: u16) -> u32 {
        // low takes the inputs in, high lets them move on
        p.GPIOA.bsrr().write(|w| w.br15().set_bit());
        cortex_m::asm::delay(16);
        p.GPIOA.bsrr().write(|w| w.bs15().set_bit());
        let [high, low] = bridges.to_be_bytes(); // the register of S1 to S4 comes first in the chain, so its byte goes last
        let mut got = [0u8; 4];
        for (out, got) in [0, 0, high, low].into_iter().zip(&mut got) {
            while p.SPI1.sr().read().txe().bit_is_clear() {}
            unsafe { write_volatile(p.SPI1.dr().as_ptr() as *mut u8, out) };
            while p.SPI1.sr().read().rxne().bit_is_clear() {}
            *got = unsafe { read_volatile(p.SPI1.dr().as_ptr() as *const u8) };
        }
        while p.SPI1.sr().read().bsy().bit_is_set() {}
        // the edge from low to high shows the new state at the outputs. It also takes the inputs in once more, which does no harm
        p.GPIOA.bsrr().write(|w| w.br15().set_bit());
        cortex_m::asm::delay(16);
        p.GPIOA.bsrr().write(|w| w.bs15().set_bit());
        u32::from_le_bytes(got) // the register of DI1 to DI8 is the first to arrive
    }

    pub fn enable(&mut self, p: &Peripherals) {
        p.GPIOD.bsrr().write(|w| w.br0().set_bit());
    }
}

/// The converter goes round its fifteen channels without end, sixteen conversions for each.
pub struct Converter {
    at: usize,
    raw: [u32; 15],
    pub rounds: u32,
}

impl Converter {
    pub fn new(p: &Peripherals) -> Converter {
        let a = &p.ADC;
        a.cr().modify(|_, w| w.advregen().set_bit());
        cortex_m::asm::delay(CLOCK / 1_000_000 * 30);
        a.cfgr2().modify(|_, w| unsafe { w.ckmode().bits(2).ovsr().bits(3).ovss().bits(0).ovse().set_bit() }); // 16 MHz, 16 conversions added up
        a.cr().modify(|_, w| w.adcal().set_bit());
        while a.cr().read().adcal().bit_is_set() {}
        cortex_m::asm::delay(100);
        a.isr().write(|w| w.adrdy().clear_bit_by_one());
        a.cr().modify(|_, w| w.aden().set_bit());
        while a.isr().read().adrdy().bit_is_clear() {}
        p.ADC.ccr().modify(|_, w| w.vrefen().set_bit());
        a.smpr().modify(|_, w| unsafe { w.smp1().bits(6) }); // 79.5 clocks: 5 us. The capacitor of 100 nF at each pin holds the voltage meanwhile
        let mut c = Converter { at: 0, raw: [0; 15], rounds: 0 };
        c.start(p);
        c
    }

    fn start(&mut self, p: &Peripherals) {
        p.ADC.isr().write(|w| w.ccrdy().clear_bit_by_one());
        p.ADC.chselr0().write(|w| unsafe { w.bits(1 << CHANNELS[self.at]) });
        while p.ADC.isr().read().ccrdy().bit_is_clear() {}
        p.ADC.cr().modify(|_, w| w.adstart().set_bit());
    }

    /// Call it often. Takes a finished result and starts the next channel.
    pub fn work(&mut self, p: &Peripherals) {
        if p.ADC.isr().read().eoc().bit_is_set() {
            self.raw[self.at] = p.ADC.dr().read().bits() & 0xFFFF; // reading clears the flag
            self.at = (self.at + 1) % CHANNELS.len();
            if self.at == 0 {
                self.rounds = self.rounds.wrapping_add(1);
            }
            self.start(p);
        }
    }

    pub fn sample(&self, inputs: u32) -> Sample {
        let made = unsafe { read_volatile(0x1FFF_75AA as *const u16) }; // ST DS12766, table 5: at 3.0 V
        let supply = analog::supply(self.raw[REFERENCE], made);
        // the feeds come through 100 and 10 kOhm: eleven times the pin, and millivolts() gives twice the pin
        let feed = |i: usize| analog::millivolts(self.raw[i], supply) * 11 / 2;
        Sample {
            inputs,
            analog: AI.map(|i| self.raw[i]),
            vacuum: self.raw[VACUUM],
            supply,
            feeds: [feed(L24), feed(S24), feed(V12)],
        }
    }
}

/// The RS485 line. The unit itself switches the driver on while it sends.
pub struct Serial {
    pub got: [u8; 256],
    pub n: usize,
    broken: bool,
}

impl Serial {
    pub fn new(p: &Peripherals) -> Serial {
        let u = &p.USART1;
        u.brr().write(|w| unsafe { w.bits((CLOCK + BAUD / 2) / BAUD) });
        u.cr2().modify(|_, w| w.rtoen().set_bit());
        u.rtor().write(|w| unsafe { w.bits(PAUSE) });
        u.cr3().modify(|_, w| w.dem().set_bit());
        u.cr1().modify(|_, w| unsafe {
            w.dedt().bits(16).deat().bits(16).fifoen().set_bit().te().set_bit().re().set_bit().ue().set_bit()
        });
        Serial { got: [0; 256], n: 0, broken: false }
    }

    /// Call it at least every 0.6 ms: eight bytes fit into the unit. True when a frame is complete.
    pub fn work(&mut self, p: &Peripherals) -> bool {
        let u = &p.USART1;
        while u.isr().read().rxne().bit_is_set() {
            let s = u.isr().read();
            if s.fe().bit_is_set() || s.ore().bit_is_set() || s.nf().bit_is_set() {
                self.broken = true;
                u.icr().write(|w| w.fecf().clear_bit_by_one().orecf().clear_bit_by_one().ncf().clear_bit_by_one());
            }
            let b = u.rdr().read().bits() as u8;
            if self.n < self.got.len() {
                self.got[self.n] = b;
                self.n += 1;
            } else {
                self.broken = true;
            }
        }
        if u.isr().read().rtof().bit_is_set() {
            u.icr().write(|w| w.rtocf().clear_bit_by_one());
            let fine = self.n > 0 && !self.broken;
            if !fine {
                self.clear();
            }
            return fine;
        }
        false
    }

    pub fn clear(&mut self) {
        self.n = 0;
        self.broken = false;
    }

    /// Sends and calls `meanwhile` all the time. The receiver hears our own bytes, they are thrown away unless `echo` is asked for.
    pub fn send(&mut self, p: &Peripherals, b: &[u8], echo: bool, mut meanwhile: impl FnMut()) {
        let u = &p.USART1;
        if !echo {
            u.cr1().modify(|_, w| w.re().clear_bit());
        }
        u.icr().write(|w| w.tccf().clear_bit_by_one());
        for x in b {
            while u.isr().read().txe().bit_is_clear() {
                meanwhile();
            }
            u.tdr().write(|w| unsafe { w.bits(u32::from(*x)) });
            if echo {
                self.work(p);
            }
        }
        while u.isr().read().tc().bit_is_clear() {
            meanwhile();
            if echo {
                self.work(p);
            }
        }
        if !echo {
            u.cr1().modify(|_, w| w.re().set_bit());
            self.clear();
        }
    }
}

/// The setup and the corrections of the analog channels in the last page of the program memory.
pub mod store {
    use super::*;

    const PAGE: u32 = 63;
    pub const AT: u32 = 0x0800_0000 + PAGE * 2048;
    const TRIMS: usize = ANALOG + CURRENTS;
    /// Setup, corrections and their sum, filled up to pairs because the memory is written in pairs.
    const LEN: usize = (WORDS / 2 + TRIMS + 2) & !1;

    pub struct Kept {
        pub setup: [u16; WORDS],
        pub trim_in: [Trim; ANALOG],
        pub trim_out: [Trim; CURRENTS],
    }

    fn sum(w: &[u32]) -> u32 {
        w.iter().fold(0x5231_5231, |s, v| s.rotate_left(5) ^ v)
    }

    pub fn read() -> Option<Kept> {
        let w: [u32; LEN] = core::array::from_fn(|k| unsafe { read_volatile((AT + 4 * k as u32) as *const u32) });
        if sum(&w[..LEN - 1]) != w[LEN - 1] {
            return None;
        }
        let trim = |i: usize| Trim { gain: (w[WORDS / 2 + i] >> 16) as u16, zero: w[WORDS / 2 + i] as u16 as i16 };
        Some(Kept {
            setup: core::array::from_fn(|i| (w[i / 2] >> (16 * (i % 2))) as u16),
            trim_in: core::array::from_fn(trim),
            trim_out: core::array::from_fn(|i| trim(ANALOG + i)),
        })
    }

    pub fn setup(k: &Kept) -> Setup {
        Setup::from_words(&k.setup).unwrap_or(Setup::EMPTY)
    }

    /// Takes about 25 ms. The outputs have to be off before.
    pub fn write(p: &Peripherals, k: &Kept) {
        let mut w = [0u32; LEN];
        for (i, v) in k.setup.iter().enumerate() {
            w[i / 2] |= u32::from(*v) << (16 * (i % 2));
        }
        for (i, t) in k.trim_in.iter().chain(&k.trim_out).enumerate() {
            w[WORDS / 2 + i] = u32::from(t.gain) << 16 | u32::from(t.zero as u16);
        }
        w[LEN - 1] = sum(&w[..LEN - 1]);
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
    pub const SUPPLY: usize = 1;
    pub const FEEDS: usize = 2; // three
    pub const HALVES: usize = 5;
    pub const INPUTS: usize = 6;
    pub const ECHO: usize = 7;
    pub const LOW: usize = 8; // six currents at 4 mA
    pub const HIGH: usize = 14; // six currents at 20 mA
    pub const OPEN: usize = 20; // four inputs without their shunt
    pub const VACUUM: usize = 24;
    pub const LOW_LEAST: usize = 25;
    pub const LOW_MOST: usize = 26;
    pub const HIGH_LEAST: usize = 27;
    pub const HIGH_MOST: usize = 28;
    pub const OPEN_LEAST: usize = 29;
    pub const COUNT: usize = 30;

    const AT: *mut u32 = 0x2000_0000 as *mut u32;

    pub fn put(place: usize, v: u32) {
        assert!(place < COUNT);
        unsafe { write_volatile(AT.add(place), v) };
    }

    pub fn clear() {
        (0..COUNT).for_each(|i| put(i, 0));
    }
}

/// Starts the chip again after `ms` without a sign of life.
pub fn watchdog(p: &Peripherals, ms: u32) {
    p.IWDG.kr().write(|w| unsafe { w.bits(0xCCCC) });
    p.IWDG.kr().write(|w| unsafe { w.bits(0x5555) });
    p.IWDG.pr().write(|w| unsafe { w.bits(3) }); // 32 kHz / 32: 1 ms
    p.IWDG.rlr().write(|w| unsafe { w.bits(ms.min(4095) as u16) });
}

pub fn alive(p: &Peripherals) {
    p.IWDG.kr().write(|w| unsafe { w.bits(0xAAAA) });
}

/// Counts milliseconds.
pub fn clock(core: &mut cortex_m::Peripherals) {
    core.SYST.set_clock_source(cortex_m::peripheral::syst::SystClkSource::Core);
    core.SYST.set_reload(CLOCK / 1000 - 1);
    core.SYST.clear_current();
    core.SYST.enable_counter();
}
