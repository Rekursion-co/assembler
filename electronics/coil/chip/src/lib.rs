//! Registers of the STM32G030F6 in the metal switch I1 and in the force button F1. Never run on a chip.
//!
//! | Pin | What |
//! |---|---|
//! | PA0 | lamp |
//! | PA1 | I1: output, divided by 11 |
//! | PA2 | wire CAL, open drain, USART2 on one wire |
//! | PA4 | amplifier on when low |
//! | PA5 | coil: high is A (upper coil of I1, force coil of F1), low is B |
//! | PA6 | output of the amplifier: timer 3 counts its swings |
//! | PA7 | I1: output on. F1: pulses of timer 17 for the output voltage |
//!
//! Timer 3 counts the swings of a group and starts again. Each start makes timer 1 write down its count, and channel 1 of the DMA carries that into the memory.
//! So no instruction of the program touches the time of a mark. The numbers of the requests and triggers stand in ST RM0454, tables 41 (DMAMUX) and 74 (timer 1).
#![no_std]

use core::cell::UnsafeCell;
use core::ptr::{read_volatile, write_volatile};
use core::sync::atomic::{AtomicU32, Ordering};

use coil_core::swing::{self, MOST, Plan};
use coil_core::{Chip, Kept};
use cortex_m_rt::exception;
use sense::{FRAME, Frame, POINTS, Reader, Sensor, Table, answer};
pub use stm32g0::stm32g030::{self as chip, Peripherals};

/// Clock of the processor and of all timers.
pub const CLOCK: u32 = 64_000_000;
const BAUD: u32 = 57_600;
/// Steps of the pulse for the output of F1: 15.6 kHz.
pub const PULSE: u32 = 4096;

/// What differs between the two boards.
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Board {
    Metal,
    Force,
}

fn clocks(p: &Peripherals) {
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
    p.RCC.iopenr().modify(|_, w| w.gpioaen().set_bit());
    p.RCC.ahbenr().modify(|_, w| w.dma1en().set_bit());
    p.RCC.apbenr1().modify(|_, w| w.tim3en().set_bit().usart2en().set_bit());
    p.RCC.apbenr2().modify(|_, w| w.tim1en().set_bit().tim14en().set_bit().tim17en().set_bit().adcen().set_bit());
}

/// Two bits for each pin: 0 in, 1 out, 2 other function, 3 analog.
fn two(old: u32, pins: &[(u8, u32)]) -> u32 {
    pins.iter().fold(old, |v, (pin, m)| v & !(3 << (2 * pin)) | m << (2 * pin))
}

fn pins(p: &Peripherals, board: Board) {
    let a = &p.GPIOA;
    // output off and amplifier off before any pin becomes an output
    a.bsrr().write(|w| w.br7().set_bit().bs4().set_bit());
    a.otyper().modify(|_, w| w.ot2().set_bit());
    // PA2: function 1 USART2_TX. PA6: 1 TIM3_CH1. PA7: 5 TIM17_CH1
    a.afrl().modify(|r, w| unsafe { w.bits(r.bits() & !(15 << 8 | 15 << 24 | 15 << 28) | 1 << 8 | 1 << 24 | 5 << 28) });
    let seven = if board == Board::Metal { 1 } else { 2 };
    a.moder().modify(|r, w| unsafe {
        w.bits(two(r.bits(), &[(0, 1), (1, 3), (2, 2), (3, 3), (4, 1), (5, 1), (6, 2), (7, seven)]))
    });
}

static MS: AtomicU32 = AtomicU32::new(0);

#[exception]
fn SysTick() {
    MS.store(MS.load(Ordering::Relaxed).wrapping_add(1), Ordering::Relaxed); // nobody else writes it
}

/// Milliseconds since the start.
pub fn now() -> u32 {
    MS.load(Ordering::Relaxed)
}

/// Memory that the DMA writes and the program reads after the DMA has finished with it.
struct Shared<T>(UnsafeCell<T>);
unsafe impl<T> Sync for Shared<T> {}
static MARKS: Shared<[u16; MOST]> = Shared(UnsafeCell::new([0; MOST]));
const EARS: usize = 64;
static HEARD: Shared<[u8; EARS]> = Shared(UnsafeCell::new([0; EARS]));

/// Inputs of the converter.
const OUT: u8 = 1;
const WARM: u8 = 12;
const REFERENCE: u8 = 13;

pub struct Unit {
    p: Peripherals,
    board: Board,
    plan: Plan,
    turn: usize,
    /// Running means, 64 times their size.
    supply: u32,
    warm: i32,
}

impl Unit {
    /// Clocks, pins, timers, converter. The amplifier runs from now on.
    pub fn new(board: Board) -> Unit {
        let p = unsafe { Peripherals::steal() };
        clocks(&p);
        pins(&p, board);
        // timer 14 counts microseconds
        p.TIM14.psc().write(|w| unsafe { w.bits(CLOCK / 1_000_000 - 1) });
        p.TIM14.egr().write(|w| w.ug().set_bit());
        p.TIM14.cr1().modify(|_, w| w.cen().set_bit());
        // timer 3 counts the edges of its input 1: mode 7 of SMCR, trigger 5. Every new round is a signal for others: MMS 2
        p.TIM3.ccmr1_input().write(|w| unsafe { w.bits(1) });
        p.TIM3.smcr().write(|w| unsafe { w.bits(5 << 4 | 7) });
        p.TIM3.cr2().write(|w| unsafe { w.bits(2 << 4) });
        // timer 1 runs free. Its channel 1 takes the count at trigger 2, which is timer 3: CC1S 3, TS 2. The request goes to the DMA
        p.TIM1.arr().write(|w| unsafe { w.bits(0xFFFF) });
        p.TIM1.smcr().write(|w| unsafe { w.bits(2 << 4) });
        p.TIM1.ccmr1_input().write(|w| unsafe { w.bits(3) });
        p.TIM1.ccer().write(|w| unsafe { w.bits(1) });
        p.TIM1.cr1().modify(|_, w| w.cen().set_bit());
        p.DMAMUX.ccr(0).write(|w| unsafe { w.bits(20) }); // TIM1_CH1
        p.DMA1.ch1().par().write(|w| unsafe { w.bits(p.TIM1.ccr1().as_ptr() as u32) });
        if board == Board::Force {
            p.TIM17.arr().write(|w| unsafe { w.bits(PULSE - 1) });
            p.TIM17.ccmr1_output().write(|w| unsafe { w.bits(6 << 4 | 1 << 3) }); // high below the value, taken over at the start of a round
            p.TIM17.ccer().write(|w| unsafe { w.bits(1) });
            p.TIM17.bdtr().modify(|_, w| w.moe().set_bit());
            p.TIM17.cr1().modify(|_, w| w.cen().set_bit());
        }
        converter(&p);
        p.GPIOA.bsrr().write(|w| w.br4().set_bit());
        let plan = if board == Board::Metal { swing::METAL } else { swing::FORCE };
        let mut u = Unit { p, board, plan, turn: 0, supply: 0, warm: 0 };
        u.supply = u.volts() * 64;
        u.warm = u.degrees() * 64;
        u
    }

    pub fn micros(&self) -> u16 {
        self.p.TIM14.cnt().read().bits() as u16
    }

    /// One conversion, 0 to 4095.
    fn read(&self, input: u8) -> u32 {
        let a = &self.p.ADC;
        a.isr().write(|w| unsafe { w.bits(1 << 13) }); // CCRDY
        a.chselr0().write(|w| unsafe { w.bits(1 << input) });
        while a.isr().read().bits() & 1 << 13 == 0 {}
        a.cr().modify(|_, w| w.adstart().set_bit());
        while a.isr().read().eoc().bit_is_clear() {}
        a.dr().read().bits() & 0xFFFF
    }

    /// Supply of the chip in mV, from its reference, which ST has measured at 3.0 V.
    fn volts(&self) -> u32 {
        let made = u32::from(unsafe { read_volatile(0x1FFF_75AA as *const u16) });
        3000 * made / self.read(REFERENCE).max(1)
    }

    /// Warmth in 0.1 °C: 30 °C at the number that ST has measured at 3.0 V, and 2.5 mV for 1 °C (DS12991).
    fn degrees(&self) -> i32 {
        let made = i32::from(unsafe { read_volatile(0x1FFF_75A8 as *const u16) });
        let got = (self.read(WARM) * self.supply_mv() / 3000) as i32;
        300 + (got - made) * 30_000 / (4095 * 25 / 10)
    }

    pub fn supply_mv(&self) -> u32 {
        if self.supply == 0 { 3300 } else { self.supply / 64 }
    }

    /// Call it now and then: keeps the means of supply and warmth.
    pub fn look(&mut self) {
        self.supply = self.supply - self.supply / 64 + self.volts();
        self.warm = self.warm - self.warm / 64 + self.degrees();
    }

    /// I1: voltage at the output in mV.
    pub fn out_mv(&self) -> u32 {
        self.read(OUT) * self.supply_mv() / 4095 * 11
    }

    /// I1: the transistor of the output.
    pub fn switch(&self, on: bool) {
        self.p.GPIOA.bsrr().write(|w| if on { w.bs7().set_bit() } else { w.br7().set_bit() });
    }

    /// F1: the voltage at the output in uV.
    pub fn show(&self, uv: i32) {
        let n = coil_core::button::pulse(uv, self.supply_mv(), PULSE);
        self.p.TIM17.ccr1().write(|w| unsafe { w.bits(n) });
    }

    pub fn lamp(&self, on: bool) {
        self.p.GPIOA.bsrr().write(|w| if on { w.bs0().set_bit() } else { w.br0().set_bit() });
    }

    /// Lets one coil swing and gives the sum of its times, see [`swing::length`]. None after the time that the slowest sound coil takes.
    pub fn coil(&mut self, a: bool) -> Option<u32> {
        let p = &self.p;
        let n = self.plan.skip + self.plan.marks;
        let swings = u32::from(self.plan.swings[self.turn % 8]);
        p.GPIOA.bsrr().write(|w| if a { w.bs5().set_bit() } else { w.br5().set_bit() });
        p.TIM3.cr1().modify(|_, w| w.cen().clear_bit());
        p.TIM3.arr().write(|w| unsafe { w.bits(swings - 1) });
        p.TIM3.egr().write(|w| w.ug().set_bit());
        // that was a signal too: throw its mark away before the DMA listens
        cortex_m::asm::delay(8);
        let _ = p.TIM1.ccr1().read();
        p.TIM1.sr().write(|w| unsafe { w.bits(0) });
        let d = p.DMA1.ch1();
        d.cr().write(|w| unsafe { w.bits(0) });
        p.DMA1.ifcr().write(|w| unsafe { w.bits(0xF) });
        d.mar().write(|w| unsafe { w.bits(MARKS.0.get() as u32) });
        d.ndtr().write(|w| unsafe { w.bits(n as u32) });
        // highest place in the queue, 16 bits on both sides, memory goes on, on
        d.cr().write(|w| unsafe { w.bits(3 << 12 | 1 << 10 | 1 << 8 | 1 << 7 | 1) });
        p.TIM1.dier().write(|w| unsafe { w.bits(1 << 9) });
        p.TIM3.cr1().modify(|_, w| w.cen().set_bit());
        let most = (u64::from(swings) * n as u64 * 1_000_000 / swing::LEAST_HZ) as u16;
        let start = self.micros();
        let mut there = true;
        while p.DMA1.isr().read().bits() & 1 << 1 == 0 {
            if self.micros().wrapping_sub(start) > most {
                there = false;
                break;
            }
        }
        p.TIM1.dier().write(|w| unsafe { w.bits(0) });
        d.cr().write(|w| unsafe { w.bits(0) });
        if !there {
            return None;
        }
        let marks: [u16; MOST] = unsafe { read_volatile(MARKS.0.get()) };
        swing::length(self.plan, self.turn, CLOCK, &marks[..n])
    }

    /// Swings of one coil in 1 s, for the test stand.
    pub fn hertz(&mut self, a: bool) -> u32 {
        let half = self.plan.marks as u64 / 2;
        let swings = u64::from(self.plan.swings[self.turn % 8]);
        self.coil(a).map_or(0, |t| (half * half * swings * u64::from(CLOCK) / u64::from(t.max(1))) as u32)
    }
}

impl Chip for Unit {
    fn measure(&mut self) -> Option<i32> {
        self.turn = (self.turn + 1) % 8;
        let (a, b) = (self.coil(true)?, self.coil(false)?);
        // the raw number of F1 rises with the force: the gap gets smaller, the coil A quicker
        Some(if self.board == Board::Metal { swing::raw(a, b) } else { swing::raw(b, a) })
    }

    fn warm(&mut self) -> i16 {
        (self.warm / 64) as i16
    }

    fn number(&self) -> [u8; 12] {
        let w: [u32; 3] = core::array::from_fn(|i| unsafe { read_volatile((0x1FFF_7590 as *const u32).add(i)) });
        let mut out = [0; 12];
        out.chunks_mut(4).zip(w).for_each(|(o, w)| o.copy_from_slice(&w.to_le_bytes()));
        out
    }

    fn keep(&mut self, k: &Kept) -> bool {
        store::write(&self.p, k);
        store::read() == Some(*k)
    }

    fn now(&mut self) -> u32 {
        now()
    }
}

fn converter(p: &Peripherals) {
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
    a.smpr().modify(|_, w| unsafe { w.smp1().bits(6) }); // 79.5 clocks: 5 us, the thermometer asks for that
    cortex_m::asm::delay(CLOCK / 1_000_000 * 120); // and for 120 us after it is switched on
}

/// The wire CAL: one pin that speaks and hears. The DMA takes in what comes while a coil is measured.
pub struct Wire {
    at: usize,
    last: u32,
    reader: Reader,
    now: Table,
    new: Table,
}

impl Wire {
    pub fn new(u: &Unit, table: Table) -> Wire {
        let s = &u.p.USART2;
        s.brr().write(|w| unsafe { w.bits((CLOCK + BAUD / 2) / BAUD) });
        s.cr3().modify(|_, w| w.hdsel().set_bit().dmar().set_bit().ovrdis().set_bit());
        s.cr1().modify(|_, w| w.te().set_bit().re().set_bit().ue().set_bit());
        u.p.DMAMUX.ccr(1).write(|w| unsafe { w.bits(52) }); // USART2_RX
        let d = u.p.DMA1.ch2();
        d.par().write(|w| unsafe { w.bits(s.rdr().as_ptr() as u32) });
        d.mar().write(|w| unsafe { w.bits(HEARD.0.get() as u32) });
        d.ndtr().write(|w| unsafe { w.bits(EARS as u32) });
        d.cr().write(|w| unsafe { w.bits(1 << 7 | 1 << 5 | 1) }); // bytes, memory goes on, round and round
        Wire { at: 0, last: 0, reader: Reader::default(), now: table, new: Table::default() }
    }

    fn head(&self, u: &Unit) -> usize {
        (EARS - u.p.DMA1.ch2().ndtr().read().bits() as usize) % EARS
    }

    /// Call it at least every 10 ms. A question takes as long as its measurements.
    pub fn work<S: Sensor>(&mut self, s: &mut S, unit: impl Fn(&S) -> &Unit) {
        let head = self.head(unit(s));
        if head == self.at {
            if now().wrapping_sub(self.last) > 5 {
                self.reader.quiet();
            }
            return;
        }
        self.last = now();
        while self.at != head {
            let b = unsafe { read_volatile((HEARD.0.get() as *const u8).add(self.at)) };
            self.at = (self.at + 1) % EARS;
            if let Some(q) = self.reader.byte(b) {
                let a = answer(s, &mut self.now, &mut self.new, &q);
                self.send(unit(s), &a);
                return;
            }
        }
    }

    fn send(&mut self, u: &Unit, f: &Frame) {
        let mut b = [0u8; FRAME];
        let n = f.send(&mut b);
        let s = &u.p.USART2;
        s.cr1().modify(|_, w| w.re().clear_bit()); // or it would hear itself
        s.icr().write(|w| w.tccf().clear_bit_by_one());
        for x in &b[..n] {
            while s.isr().read().txe().bit_is_clear() {}
            s.tdr().write(|w| unsafe { w.bits(u32::from(*x)) });
            alive(u);
        }
        while s.isr().read().tc().bit_is_clear() {}
        s.cr1().modify(|_, w| w.re().set_bit());
        self.at = self.head(u);
        self.reader.quiet();
    }
}

/// Table and limits in the last page of the program memory.
pub mod store {
    use super::*;

    const PAGE: u32 = 15;
    pub const AT: u32 = 0x0800_0000 + PAGE * 2048;
    /// Number of points, points, both limits, warmth and whether there are limits, sum. An even number: the memory is written in pairs.
    const LEN: usize = 1 + 2 * POINTS + 2 + 1 + 2;

    fn sum(w: &[u32]) -> u32 {
        w.iter().fold(0x5EE5_C011, |s, v| s.rotate_left(5) ^ v)
    }

    pub fn read() -> Option<Kept> {
        let w: [u32; LEN] = core::array::from_fn(|k| unsafe { read_volatile((AT + 4 * k as u32) as *const u32) });
        if sum(&w[..LEN - 1]) != w[LEN - 1] {
            return None;
        }
        let table = Table {
            n: w[0] as usize,
            raw: core::array::from_fn(|i| w[1 + i] as i32),
            value: core::array::from_fn(|i| w[1 + POINTS + i] as i32),
        };
        let r = 1 + 2 * POINTS;
        let limits = (w[r + 2] >> 16 == 1).then_some((w[r] as i32, w[r + 1] as i32));
        Some(Kept { table, limits, warm: w[r + 2] as u16 as i16 })
    }

    /// Takes about 25 ms. The processor stands still meanwhile, the output keeps its state.
    pub fn write(p: &Peripherals, k: &Kept) {
        let mut w = [0u32; LEN];
        w[0] = k.table.n as u32;
        for i in 0..POINTS {
            w[1 + i] = k.table.raw[i] as u32;
            w[1 + POINTS + i] = k.table.value[i] as u32;
        }
        let r = 1 + 2 * POINTS;
        if let Some((on, off)) = k.limits {
            (w[r], w[r + 1]) = (on as u32, off as u32);
        }
        w[r + 2] = u32::from(k.limits.is_some()) << 16 | u32::from(k.warm as u16);
        w[LEN - 1] = sum(&w[..LEN - 1]);
        let f = &p.FLASH;
        f.keyr().write(|x| unsafe { x.bits(0x4567_0123) });
        f.keyr().write(|x| unsafe { x.bits(0xCDEF_89AB) });
        // busy, and busy with the settings (ST RM0454, 3.7.4)
        let wait = || while f.sr().read().bits() & (1 << 16 | 1 << 18) != 0 {};
        wait();
        // the old flags of errors would refuse the write
        f.sr().write(|x| unsafe { x.bits(0xC3FB) });
        f.cr().modify(|r, x| unsafe { x.bits(r.bits() & !(0x7F << 3) | PAGE << 3 | 1 << 1) }); // page, erase
        f.cr().modify(|r, x| unsafe { x.bits(r.bits() | 1 << 16) }); // start
        wait();
        f.cr().modify(|r, x| unsafe { x.bits(r.bits() & !(1 << 1) | 1) }); // write
        for (i, two) in w.chunks(2).enumerate() {
            let at = (AT + 8 * i as u32) as *mut u32;
            unsafe {
                write_volatile(at, two[0]);
                write_volatile(at.add(1), two[1]);
            }
            wait();
        }
        f.cr().modify(|r, x| unsafe { x.bits(r.bits() & !1 | 1 << 31) }); // lock
    }

    const _: () = assert!(LEN % 2 == 0 && LEN * 4 <= 2048);
}

/// Values that the test stand reads over SWD. They lie at the start of the memory, which memory.x keeps free. loader.json has the same places.
pub mod stand {
    use super::*;

    /// 1 when a program runs and, on the test stand, when its measurements are done.
    pub const READY: usize = 0;
    pub const SUPPLY: usize = 1; // mV
    pub const WARM: usize = 2; // 0.1 °C
    pub const COIL_A: usize = 3; // Hz
    pub const COIL_B: usize = 4; // Hz
    pub const RAW: usize = 5; // 0.1 ppm, with a sign
    pub const SPREAD: usize = 6; // 0.1 ppm
    pub const OUT_ON: usize = 7; // I1, mV
    pub const OUT_OFF: usize = 8; // I1, mV
    pub const COUNT: usize = 9;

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
pub fn watchdog(u: &Unit, ms: u32) {
    let w = &u.p.IWDG;
    w.kr().write(|w| unsafe { w.bits(0xCCCC) });
    w.kr().write(|w| unsafe { w.bits(0x5555) });
    w.pr().write(|w| unsafe { w.bits(3) }); // 32 kHz / 32: 1 ms
    w.rlr().write(|w| unsafe { w.bits(ms.min(4095) as u16) });
}

pub fn alive(u: &Unit) {
    u.p.IWDG.kr().write(|w| unsafe { w.bits(0xAAAA) });
}

/// Starts the interrupt of every millisecond.
pub fn clock(core: &mut cortex_m::Peripherals) {
    core.SYST.set_clock_source(cortex_m::peripheral::syst::SystClkSource::Core);
    core.SYST.set_reload(CLOCK / 1000 - 1);
    core.SYST.clear_current();
    core.SYST.enable_interrupt();
    core.SYST.enable_counter();
}

/// Lets time pass until the next step of so many microseconds.
pub struct Pace(u16);

impl Pace {
    pub fn new(u: &Unit) -> Pace {
        Pace(u.micros())
    }

    pub fn wait(&mut self, u: &Unit, step: u32) {
        while u32::from(u.micros().wrapping_sub(self.0)) < step {}
        self.0 = u.micros();
    }
}

/// Everything that both programs for the test stand share: coils, supply, warmth.
pub fn test(u: &mut Unit) {
    let start = now();
    while now().wrapping_sub(start) < 50 {
        u.look();
    }
    stand::put(stand::SUPPLY, u.supply_mv());
    stand::put(stand::WARM, u.warm() as u16 as u32);
    stand::put(stand::COIL_A, u.hertz(true));
    stand::put(stand::COIL_B, u.hertz(false));
    let (mut sum, mut low, mut high) = (0i64, i32::MAX, i32::MIN);
    for _ in 0..64 {
        let Some(r) = u.measure() else { return }; // spread stays 0, which is outside of the limits
        sum += i64::from(r);
        (low, high) = (low.min(r), high.max(r));
        alive(u);
    }
    stand::put(stand::RAW, (sum / 64) as i32 as u32);
    stand::put(stand::SPREAD, high.abs_diff(low));
}

/// The program of all three force buttons.
pub fn button(variant: coil_core::button::Variant) -> ! {
    use coil_core::button::{Button, PERIOD};
    let mut core = cortex_m::Peripherals::take().unwrap();
    stand::clear();
    let unit = Unit::new(Board::Force);
    clock(&mut core);
    let mut b = Button::new(unit, variant, store::read());
    let mut wire = Wire::new(&b.chip, b.kept.table);
    let mut pace = Pace::new(&b.chip);
    watchdog(&b.chip, 200);
    stand::put(stand::READY, 1);
    loop {
        pace.wait(&b.chip, PERIOD);
        b.chip.look();
        let uv = b.step();
        b.chip.show(uv);
        // steady: it works. Two flashes a second: no table yet
        b.chip.lamp(if b.ready() { uv > 0 } else { now() % 500 < 50 });
        wire.work(&mut b, |b| &b.chip);
        alive(&b.chip);
    }
}
