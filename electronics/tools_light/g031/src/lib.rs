//! What T1 and G1 share of the STM32G031G8: clock, wire CAL, last page of the program memory, values for the test stand. Never run on a chip.
#![no_std]

use core::ptr::{addr_of_mut, read_volatile, write_volatile};

use sense::{FRAME, Frame, Reader, Table};
pub use stm32g0::stm32g031::{self as chip, Peripherals};

/// Baud of the wire CAL, electronics/sensors.md.
pub const BAUD: u32 = 57_600;

/// Runs at `mhz`: 32 or 64, from the 16 MHz of the chip. Switches on the ports, the timers 1 and 3, SPI1, USART1, the converter and the memory mover.
pub fn clocks(p: &Peripherals, mhz: u32) {
    p.FLASH.acr().modify(|_, w| unsafe { w.latency().bits(2).prften().set_bit().icen().set_bit() });
    while p.FLASH.acr().read().latency().bits() != 2 {}
    // 16 MHz x 8 / R: R is 2 or 4
    let r = if mhz == 64 { 1 } else { 3 };
    p.RCC
        .pllcfgr()
        .write(|w| unsafe { w.pllsrc().bits(2).pllm().bits(0).plln().bits(8).pllr().bits(r).pllren().set_bit() });
    p.RCC.cr().modify(|_, w| w.pllon().set_bit());
    while p.RCC.cr().read().pllrdy().bit_is_clear() {}
    p.RCC.cfgr().modify(|_, w| unsafe { w.sw().bits(2) });
    while p.RCC.cfgr().read().sws().bits() != 2 {}
    p.RCC.ahbenr().modify(|r, w| unsafe { w.bits(r.bits() | 1) }); // DMA1 and its switchboard
    p.RCC.iopenr().modify(|r, w| unsafe { w.bits(r.bits() | 0b111) }); // ports A, B, C
    p.RCC.apbenr1().modify(|_, w| w.tim3en().set_bit().pwren().set_bit());
    p.RCC.apbenr2().modify(|_, w| {
        w.tim1en().set_bit().spi1en().set_bit().usart1en().set_bit().adcen().set_bit().syscfgen().set_bit()
    });
}

/// Fields of two bits in a register, one for each pin. For the mode: 0 in, 1 out, 2 other function, 3 analog.
pub fn two(old: u32, pins: &[(u8, u32)]) -> u32 {
    pins.iter().fold(old, |v, (pin, m)| v & !(3 << (2 * pin)) | m << (2 * pin))
}

pub fn four(old: u32, pins: &[(u8, u32)]) -> u32 {
    pins.iter().fold(old, |v, (pin, m)| v & !(15 << (4 * (pin & 7))) | m << (4 * (pin & 7)))
}

/// Starts the converter. `part`: 1 for half of the bus clock, 2 for a quarter. `wait`: number of the sampling time in SMPR.
pub fn converter(p: &Peripherals, mhz: u32, part: u8, wait: u8) {
    let a = &p.ADC;
    a.cr().modify(|_, w| w.advregen().set_bit());
    cortex_m::asm::delay(mhz * 30);
    a.cfgr2().modify(|_, w| unsafe { w.ckmode().bits(part) });
    a.cr().modify(|_, w| w.adcal().set_bit());
    while a.cr().read().adcal().bit_is_set() {}
    cortex_m::asm::delay(100);
    a.isr().write(|w| w.adrdy().clear_bit_by_one());
    a.cr().modify(|_, w| w.aden().set_bit());
    while a.isr().read().adrdy().bit_is_clear() {}
    a.ccr().modify(|_, w| w.vrefen().set_bit());
    // sampling time 1 for the fast inputs, 160.5 clocks as time 2 for the slow ones
    a.smpr().modify(|_, w| unsafe { w.smp1().bits(wait).smp2().bits(7) });
}

/// Takes one channel for all conversions that follow. `slow`: with the long sampling time.
pub fn channel(p: &Peripherals, n: u8, slow: bool) {
    let a = &p.ADC;
    a.smpr().modify(|r, w| unsafe { w.bits(r.bits() & 0xFF | if slow { 1 << (8 + n) } else { 0 }) });
    a.isr().write(|w| w.ccrdy().clear_bit_by_one());
    a.chselr0().write(|w| unsafe { w.bits(1 << n) });
    while a.isr().read().ccrdy().bit_is_clear() {}
}

/// One conversion of a slow input, started by the program.
pub fn once(p: &Peripherals, n: u8) -> u16 {
    channel(p, n, true);
    let mut sum = 0;
    for _ in 0..16 {
        p.ADC.cr().modify(|_, w| w.adstart().set_bit());
        while p.ADC.isr().read().eoc().bit_is_clear() {}
        sum += p.ADC.dr().read().bits() & 0xFFFF;
    }
    (sum / 16) as u16
}

/// Supply of the chip in millivolts, from its own reference: ST DS12992, taken at 3.0 V.
pub fn supply(p: &Peripherals) -> u32 {
    let made = u32::from(unsafe { read_volatile(0x1FFF_75AA as *const u16) });
    3000 * made / u32::from(once(p, 13)).max(1)
}

/// The channel of the memory mover that fills `to` with `n` numbers of the converter. `round`: again and again.
pub fn mover(p: &Peripherals, to: *mut u16, n: usize, round: bool) {
    let c = p.DMA1.ch(0);
    c.cr().modify(|_, w| w.en().clear_bit());
    p.DMA1.ifcr().write(|w| unsafe { w.bits(0xF) });
    unsafe {
        p.DMAMUX.ccr(0).write(|w| w.bits(5)); // the converter, ST RM0444 table 55
        c.par().write(|w| w.bits(p.ADC.dr().as_ptr() as u32));
        c.mar().write(|w| w.bits(to as u32));
        c.ndtr().write(|w| w.bits(n as u32));
        // 16 bits on both sides, high priority, memory goes on
        c.cr().write(|w| w.bits(0b10 << 12 | 1 << 10 | 1 << 8 | 1 << 7 | u32::from(round) << 5 | 1));
    }
}

/// The wire CAL on PB6: one wire, open drain. A memory mover collects the bytes, so that a long picture loses none.
pub struct Wire {
    reader: Reader,
    at: usize,
    quiet: u32,
}

const RING: usize = 64;
static mut BYTES: [u8; RING] = [0; RING];

impl Wire {
    pub fn new(p: &Peripherals, mhz: u32) -> Wire {
        p.GPIOB.afrl().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(6, 0)])) });
        p.GPIOB.otyper().modify(|r, w| unsafe { w.bits(r.bits() | 1 << 6) });
        p.GPIOB.pupdr().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(6, 1)])) });
        p.GPIOB.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(6, 2)])) });
        let u = &p.USART1;
        u.brr().write(|w| unsafe { w.bits((mhz * 1_000_000 + BAUD / 2) / BAUD) });
        u.cr3().modify(|_, w| w.hdsel().set_bit().dmar().set_bit().ovrdis().set_bit());
        u.cr1().modify(|_, w| w.te().set_bit().re().set_bit().ue().set_bit());
        let c = p.DMA1.ch(1);
        unsafe {
            p.DMAMUX.ccr(1).write(|w| w.bits(50)); // USART1 receives
            c.par().write(|w| w.bits(u.rdr().as_ptr() as u32));
            c.mar().write(|w| w.bits(addr_of_mut!(BYTES) as u32));
            c.ndtr().write(|w| w.bits(RING as u32));
            c.cr().write(|w| w.bits(1 << 7 | 1 << 5 | 1)); // bytes, round and round
        }
        Wire { reader: Reader::default(), at: 0, quiet: 0 }
    }

    /// Call it often. `ms`: a clock. Gives a frame when one is complete.
    pub fn work(&mut self, p: &Peripherals, ms: u32) -> Option<Frame> {
        let end = RING - p.DMA1.ch(1).ndtr().read().bits() as usize & 0xFFFF;
        if self.at == end % RING {
            // 20 ms without a byte: what came before was not a frame
            if ms.wrapping_sub(self.quiet) > 20 {
                self.reader.quiet();
            }
            return None;
        }
        self.quiet = ms;
        while self.at != end % RING {
            let b = unsafe { read_volatile((addr_of_mut!(BYTES) as *const u8).add(self.at)) };
            self.at = (self.at + 1) % RING;
            if let Some(f) = self.reader.byte(b) {
                return Some(f);
            }
        }
        None
    }

    /// Sends an answer. 29 bytes take 5 ms. The receiver is off meanwhile, because it would hear us.
    pub fn send(&mut self, p: &Peripherals, f: &Frame, mut meanwhile: impl FnMut()) {
        let u = &p.USART1;
        let mut out = [0; FRAME];
        let n = f.send(&mut out);
        u.cr1().modify(|_, w| w.re().clear_bit());
        u.icr().write(|w| w.tccf().clear_bit_by_one());
        for b in &out[..n] {
            while u.isr().read().txe().bit_is_clear() {
                meanwhile();
            }
            u.tdr().write(|w| unsafe { w.bits(u32::from(*b)) });
        }
        while u.isr().read().tc().bit_is_clear() {
            meanwhile();
        }
        u.cr1().modify(|_, w| w.re().set_bit());
    }
}

/// The last page of the program memory: up to 80 words and their sum.
pub mod store {
    use super::*;

    const PAGE: u32 = 31;
    pub const AT: u32 = 0x0800_0000 + PAGE * 2048;

    fn sum(w: &[u32]) -> u32 {
        w.iter().fold(0x4C49_4748, |s, v| s.rotate_left(5) ^ v)
    }

    /// `N` words, or nothing if their sum does not fit.
    pub fn read<const N: usize>() -> Option<[u32; N]> {
        let word = |k: usize| unsafe { read_volatile((AT + 4 * k as u32) as *const u32) };
        let w: [u32; N] = core::array::from_fn(word);
        (sum(&w) == word(N)).then_some(w)
    }

    /// Takes about 25 ms, the processor stands still. Gives true when it reads back.
    pub fn write<const N: usize>(p: &Peripherals, w: &[u32; N]) -> bool {
        let f = &p.FLASH;
        f.keyr().write(|x| unsafe { x.bits(0x4567_0123) });
        f.keyr().write(|x| unsafe { x.bits(0xCDEF_89AB) });
        // busy, and busy with the settings (ST RM0444, 3.7.4)
        let wait = || while f.sr().read().bits() & (1 << 16 | 1 << 18) != 0 {};
        wait();
        f.cr().modify(|_, x| unsafe { x.per().set_bit().pnb().bits(PAGE as u16) });
        f.cr().modify(|_, x| x.strt().set_bit());
        wait();
        f.cr().modify(|_, x| x.per().clear_bit().pg().set_bit());
        // always in pairs
        for i in (0..=N).step_by(2) {
            let word = |k: usize| {
                if k < N {
                    w[k]
                } else if k == N {
                    sum(w)
                } else {
                    0
                }
            };
            let at = (AT + 4 * i as u32) as *mut u32;
            unsafe {
                write_volatile(at, word(i));
                write_volatile(at.add(1), word(i + 1));
            }
            wait();
        }
        f.cr().modify(|_, x| x.pg().clear_bit().lock().set_bit());
        read::<N>() == Some(*w)
    }

    /// Words of a table: number of points, places, values.
    pub const TABLE: usize = 1 + 2 * sense::POINTS;

    pub fn put(t: &Table, w: &mut [u32]) {
        w[0] = t.n as u32;
        for i in 0..sense::POINTS {
            (w[1 + i], w[1 + sense::POINTS + i]) = (t.raw[i] as u32, t.value[i] as u32);
        }
    }

    pub fn table(w: &[u32]) -> Table {
        Table {
            n: (w[0] as usize).min(sense::POINTS),
            raw: core::array::from_fn(|i| w[1 + i] as i32),
            value: core::array::from_fn(|i| w[1 + sense::POINTS + i] as i32),
        }
    }
}

/// Number of the chip, 96 bits: ST RM0444, 40.1.
pub fn number() -> [u8; 12] {
    core::array::from_fn(|i| unsafe { read_volatile((0x1FFF_7590 as *const u8).add(i)) })
}

/// Values that the test stand reads over SWD, at the start of the memory. loader.json has the same places.
pub fn put(place: usize, v: u32) {
    assert!(place < 64);
    unsafe { write_volatile((0x2000_0000 as *mut u32).add(place), v) };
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

/// Milliseconds since the start. The clock of the core counts down from 2^24 again and again, and this adds it up.
pub struct Clock {
    last: u32,
    parts: u32,
    per_ms: u32,
    pub ms: u32,
}

impl Clock {
    pub fn new(core: &mut cortex_m::Peripherals, mhz: u32) -> Clock {
        core.SYST.set_clock_source(cortex_m::peripheral::syst::SystClkSource::Core);
        core.SYST.set_reload(0xFF_FFFF);
        core.SYST.clear_current();
        core.SYST.enable_counter();
        Clock { last: 0xFF_FFFF, parts: 0, per_ms: mhz * 1000, ms: 0 }
    }

    /// Call it at least every 0.2 s. Gives milliseconds since the start.
    pub fn now(&mut self) -> u32 {
        let v = cortex_m::peripheral::SYST::get_current();
        self.parts += self.last.wrapping_sub(v) & 0xFF_FFFF;
        self.last = v;
        self.ms = self.ms.wrapping_add(self.parts / self.per_ms);
        self.parts %= self.per_ms;
        self.ms
    }
}
