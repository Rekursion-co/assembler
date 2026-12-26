//! Registers of the STM32G474VE on D4. Never run on a chip.
//!
//! | Pin | What |
//! |---|---|
//! | PC9, PC8, PC7, PC6 | motor 1, legs A+, A-, B+, B-: timer 8, channels 4 to 1 |
//! | PD15 to PD12 | motor 2: timer 4, channels 4 to 1 |
//! | PE14, PE13, PE11, PE9 | motor 3: timer 1, channels 4 to 1 |
//! | PB1, PB0, PA7, PA6 | motor 4: timer 3, channels 4 to 1 |
//! | PA8, PA10, PB12, PB14 | drivers on, motors 1 to 4: outputs A1, B1, C1, D1 of the fast timer |
//! | PA12, PA15, PB10, PB11 | too much current, low when it happens: fault inputs 1 to 4 of the fast timer. It switches the drivers off without the program |
//! | PD10, PD11 / PD8, PD9 / PE7, PE8 / PC4, PC5 | currents A and B of motors 1 to 4: converters 5, 4, 3 and 2 |
//! | PA0, PA1 / PE2, PE3 / PD3, PD4 / PB5, PB7 | encoders 1 to 4: timers 5, 20, 2 and the low power timer |
//! | PC0, PC1, PC3, PA2 | home switches 1 to 4 |
//! | PA3, PA4, PA5 | 48 V, 24 V of the brakes, current of the brakes |
//! | PB13, PE10 | temperatures |
//! | PA9, PA11, PE12, PE15 | brakes 1 to 4, high is open |
//! | PB15 | braking resistor |
//! | PC10, PC11, PC12, PD0 | network chip: clock, in, out, select |
//! | PD1, PD2, PD5 | network chip: event (not used), reset when low, common clock |
//! | PD6, PD7 | memory of the network chip: data, clock |
//! | PE5 | red lamp |
//!
//! Time in one period of 40 us: all legs are low around the top of the counters. There timer 1 starts all five converters, and its interrupt hands the numbers
//! that were worked out in the period before to all timers at once. When the converters are done, the program works out the next ones.
#![no_std]

use core::ptr::{read_volatile, write_volatile};
use core::sync::atomic::{AtomicU16, AtomicUsize, Ordering};

pub use stm32g4::stm32g474::{self as chip, Interrupt, Peripherals, interrupt};

use step_drive::RATE;
use step_drive::board::AXES;
use step_drive::lan9252::Wire;
use step_drive::memory::Two;
use step_drive::motor::Power;
use step_drive::sense::{Raw, longer};

/// Clock of the processor and of all timers.
pub const CLOCK: u32 = 160_000_000;
/// The counters go up to this and down again.
pub const TOP: u16 = (CLOCK / RATE / 2) as u16;
/// The converters start 50 ns before the top. At the longest pulse the lower transistors have been on for 0.4 us then, and the amplifiers need 0.35 us.
/// Winding A is taken in until 0.3 us after the top, winding B until 0.95 us. The legs stay low until 1.2 us after it.
const EARLY: u16 = 8;

/// Priorities, a smaller number goes first. The program outside of interrupts can hold off `WORK`, but never `HAND`.
const HAND: u8 = 0x00;
pub const WORK: u8 = 0x40;

/// A port of 16 pins: the place of its registers. The library has a kind of its own for each port, this one serves all.
#[derive(Clone, Copy)]
struct Port(u32);

const A: Port = Port(0x4800_0000);
const B: Port = Port(0x4800_0400);
const C: Port = Port(0x4800_0800);
const D: Port = Port(0x4800_0C00);
const E: Port = Port(0x4800_1000);

impl Port {
    const MODER: u32 = 0x00;
    const OTYPER: u32 = 0x04;
    const OSPEEDR: u32 = 0x08;
    const PUPDR: u32 = 0x0C;
    const IDR: u32 = 0x10;
    const BSRR: u32 = 0x18;
    const AFR: u32 = 0x20;

    fn read(self, at: u32) -> u32 {
        unsafe { read_volatile((self.0 + at) as *const u32) }
    }

    fn write(self, at: u32, v: u32) {
        unsafe { write_volatile((self.0 + at) as *mut u32, v) }
    }

    /// Changes the bits of a mask.
    fn change(self, at: u32, mask: u32, v: u32) {
        self.write(at, self.read(at) & !mask | v);
    }
}

#[derive(Clone, Copy)]
enum Mode {
    In,
    Out,
    Open,
    Analog,
    /// Another function, with fast edges or without.
    Other(u32),
    Fast(u32),
}

/// Mode of some pins of a port.
fn set(port: Port, pins: &[u32], mode: Mode) {
    for &n in pins {
        let two = 2 * n;
        if let Mode::Other(f) | Mode::Fast(f) = mode {
            port.change(Port::AFR + 4 * (n / 8), 15 << (4 * (n % 8)), f << (4 * (n % 8)));
        }
        if let Mode::Fast(_) = mode {
            port.change(Port::OSPEEDR, 3 << two, 2 << two);
        }
        if let Mode::Open = mode {
            port.change(Port::OTYPER, 0, 1 << n);
        }
        port.change(Port::PUPDR, 3 << two, 0);
        let v = match mode {
            Mode::In => 0,
            Mode::Out | Mode::Open => 1,
            Mode::Other(_) | Mode::Fast(_) => 2,
            Mode::Analog => 3,
        };
        port.change(Port::MODER, 3 << two, v << two);
    }
}

/// Sets a pin high or low.
fn put(port: Port, n: u32, high: bool) {
    port.write(Port::BSRR, 1 << (n + if high { 0 } else { 16 }));
}

pub fn clocks(p: &Peripherals) {
    p.FLASH.acr().modify(|_, w| unsafe { w.latency().bits(4).icen().set_bit().dcen().set_bit().prften().set_bit() });
    while p.FLASH.acr().read().latency().bits() != 4 {}
    p.RCC.apb1enr1().modify(|_, w| w.pwren().set_bit());
    // above 150 MHz the core wants more voltage: range 1 boost (ST RM0440, PWR_CR5 R1MODE = 0)
    p.PWR.cr5().modify(|_, w| w.r1mode().clear_bit());
    // 16 MHz / 4 x 80 / 2 = 160 MHz, with a step at half of it
    p.RCC.cfgr().modify(|_, w| unsafe { w.hpre().bits(8) });
    p.RCC
        .pllcfgr()
        .write(|w| unsafe { w.pllsrc().bits(2).pllm().bits(3).plln().bits(80).pllr().bits(0).pllren().set_bit() });
    p.RCC.cr().modify(|_, w| w.pllon().set_bit());
    while p.RCC.cr().read().pllrdy().bit_is_clear() {}
    p.RCC.cfgr().modify(|_, w| unsafe { w.sw().bits(3) });
    while p.RCC.cfgr().read().sws().bits() != 3 {}
    cortex_m::asm::delay(400);
    p.RCC.cfgr().modify(|_, w| unsafe { w.hpre().bits(0) });
    p.RCC.ahb1enr().modify(|_, w| w.dma1en().set_bit().dmamux1en().set_bit());
    // ports A to E, converters 1 to 5
    p.RCC.ahb2enr().modify(|r, w| unsafe { w.bits(r.bits() | 0b1_1111 | 3 << 13) });
    // timers 2 to 5, SPI3, low power timer 1. Timers 1, 8 and 20, the fast timer and the switch box of the events
    p.RCC.apb1enr1().modify(|r, w| unsafe { w.bits(r.bits() | 0b1111 | 1 << 15 | 1 << 31) });
    p.RCC.apb2enr().modify(|r, w| unsafe { w.bits(r.bits() | 1 | 1 << 11 | 1 << 13 | 1 << 20 | 1 << 26) });
    let _ = p.RCC.apb2enr().read().bits();
}

/// All pins that need no timer. Resistors on the board hold drivers, brakes and braking resistor off until this has run.
pub fn pins() {
    for (port, n) in BRAKES {
        put(port, n, false);
        set(port, &[n], Mode::Out);
    }
    put(B, 15, false);
    set(B, &[15], Mode::Out);
    set(A, &[2, 3, 4, 5], Mode::Analog);
    set(B, &[13], Mode::Analog);
    set(C, &[0, 1, 3, 4, 5], Mode::Analog);
    set(D, &[8, 9, 10, 11], Mode::Analog);
    set(E, &[7, 8, 10], Mode::Analog);
    // network chip: held in reset, not selected
    put(D, 2, false);
    set(D, &[2], Mode::Open);
    put(D, 0, true);
    set(D, &[0], Mode::Out);
    set(C, &[10, 11, 12], Mode::Fast(6));
    set(D, &[1, 5], Mode::In);
    // the two wires of its memory are pulled up on the board
    put(D, 6, true);
    put(D, 7, true);
    set(D, &[6, 7], Mode::Open);
    put(E, 5, false);
    set(E, &[5], Mode::Out);
}

/// Pin of each brake: port and number.
const BRAKES: [(Port, u32); AXES] = [(A, 9), (A, 11), (E, 12), (E, 15)];

pub fn brakes(open: [bool; AXES]) {
    for ((port, n), on) in BRAKES.into_iter().zip(open) {
        put(port, n, on);
    }
}

pub fn clamp(on: bool) {
    put(B, 15, on);
}

pub fn lamp(on: bool) {
    put(E, 5, on);
}

/// Lets the network chip run or holds it.
pub fn network(run: bool) {
    put(D, 2, run);
}

/// Encoder inputs A1, B1, A2, B2 ... as they stand now.
pub fn encoder_pins() -> u8 {
    let [a, b, d, e] = [A, B, D, E].map(|p| p.read(Port::IDR));
    [a, a >> 1, e >> 2, e >> 3, d >> 3, d >> 4, b >> 5, b >> 7]
        .into_iter()
        .enumerate()
        .fold(0, |m, (i, v)| m | ((v & 1) as u8) << i)
}

// --- bridges -------------------------------------------------------------------------------------------------------

/// What the interrupt at the top gives to the timers: two sets, and which of them is complete.
static DUTY: [[AtomicU16; 16]; 2] = [const { [const { AtomicU16::new(0) }; 16] }; 2];
static WHICH: AtomicUsize = AtomicUsize::new(0);

/// All legs low, drivers off, counters running.
pub fn bridges(p: &Peripherals, core: &mut cortex_m::Peripherals) {
    macro_rules! timer {
        ($t:expr) => {{
            let t = &$t;
            t.psc().write(|w| unsafe { w.bits(0) });
            t.arr().write(|w| unsafe { w.bits(TOP as u32) });
            // high while the counter is below the number, all four channels. The numbers act at once: they change while all legs are low
            t.ccmr1_output().write(|w| unsafe { w.bits(6 << 4 | 6 << 12) });
            t.ccmr2_output().write(|w| unsafe { w.bits(6 << 4 | 6 << 12) });
            (0..4).for_each(|k| {
                t.ccr(k).write(|w| unsafe { w.bits(0) });
            });
            t.ccer().write(|w| unsafe { w.bits(0x1111) });
            t.cr1().write(|w| unsafe { w.bits(3 << 5) }); // up and down
        }};
    }
    timer!(p.TIM8);
    timer!(p.TIM4);
    timer!(p.TIM1);
    timer!(p.TIM3);
    // timers 1 and 8 have a main switch
    p.TIM1.bdtr().write(|w| unsafe { w.bits(1 << 15) });
    p.TIM8.bdtr().write(|w| unsafe { w.bits(1 << 15) });
    // channel 5 of timer 1 is high around the top and starts the converters
    p.TIM1.ccmr3_output().write(|w| unsafe { w.bits(7 << 4) });
    p.TIM1.ccr5().write(|w| unsafe { w.bits((TOP - EARLY) as u32) });
    p.TIM1.ccer().modify(|r, w| unsafe { w.bits(r.bits() | 1 << 16) });
    p.TIM1.cr2().write(|w| unsafe { w.bits(8 << 20) });
    p.TIM1.dier().write(|w| unsafe { w.bits(1) });
    set(C, &[6, 7, 8, 9], Mode::Other(4));
    set(D, &[12, 13, 14, 15], Mode::Other(2));
    set(E, &[9, 11, 13, 14], Mode::Other(2));
    set(A, &[6, 7], Mode::Other(2));
    set(B, &[0, 1], Mode::Other(2));
    guard(p);
    unsafe {
        core.NVIC.set_priority(Interrupt::TIM1_UP_TIM16, HAND);
        cortex_m::peripheral::NVIC::unmask(Interrupt::TIM1_UP_TIM16);
    }
    // all counters start within 0.1 us
    cortex_m::interrupt::free(|_| {
        p.TIM1.cr1().modify(|r, w| unsafe { w.bits(r.bits() | 1) });
        p.TIM8.cr1().modify(|r, w| unsafe { w.bits(r.bits() | 1) });
        p.TIM3.cr1().modify(|r, w| unsafe { w.bits(r.bits() | 1) });
        p.TIM4.cr1().modify(|r, w| unsafe { w.bits(r.bits() | 1) });
    });
}

/// The fast timer: four outputs that stand high, and four fault inputs that switch them low without any clock or program.
fn guard(p: &Peripherals) {
    let h = &p.HRTIM_COMMON;
    // input 1 acts on output A1 and so on. Active when low, from the pin, no filter
    h.fltinr1().write(|w| unsafe { w.bits(0x0101_0101) });
    h.fltinr2().write(|w| unsafe { w.bits(0) });
    macro_rules! one {
        ($t:expr, $n:expr) => {{
            $t.cr().write(|w| unsafe { w.bits(5 | 1 << 3) }); // slow clock, runs round and round
            $t.outr().write(|w| unsafe { w.bits(2 << 4) }); // after a fault: low
            $t.fltr().write(|w| unsafe { w.bits(1 << $n) });
            $t.set1r().write(|w| unsafe { w.bits(1) }); // stands high from now on
        }};
    }
    one!(p.HRTIM_TIMA, 0);
    one!(p.HRTIM_TIMB, 1);
    one!(p.HRTIM_TIMC, 2);
    one!(p.HRTIM_TIMD, 3);
    p.HRTIM_MASTER.cr().write(|w| unsafe { w.bits(0b1111 << 17) });
    h.odisr().write(|w| unsafe { w.bits(0b0101_0101) });
    h.icr().write(|w| unsafe { w.bits(0x3F) });
    set(A, &[12, 15], Mode::Other(13));
    set(B, &[10, 11], Mode::Other(13));
    set(A, &[8, 10], Mode::Other(13));
    set(B, &[12, 14], Mode::Other(13));
}

/// Which motors have had too much current since the last question.
pub fn trips(p: &Peripherals) -> [bool; AXES] {
    let seen = p.HRTIM_COMMON.isr().read().bits() & 0b1111;
    if seen != 0 {
        p.HRTIM_COMMON.icr().write(|w| unsafe { w.bits(seen) });
    }
    core::array::from_fn(|k| seen >> k & 1 != 0)
}

/// Drivers of a motor on or off. After a fault only this switches them on again.
pub fn drivers(p: &Peripherals, k: usize, on: bool) {
    let bit = 1 << (2 * k);
    if on {
        p.HRTIM_COMMON.oenr().write(|w| unsafe { w.bits(bit) });
    } else {
        p.HRTIM_COMMON.odisr().write(|w| unsafe { w.bits(bit) });
    }
}

/// Part of the period that each leg is high, for the next period: motor by motor A+, A-, B+, B-.
pub fn legs(all: &[[f32; 4]; AXES]) {
    let free = 1 - WHICH.load(Ordering::Relaxed);
    for (k, motor) in all.iter().enumerate() {
        for (i, v) in motor.iter().enumerate() {
            DUTY[free][4 * k + i].store((v.clamp(0.0, 1.0) * (TOP + 1) as f32) as u16, Ordering::Relaxed);
        }
    }
    WHICH.store(free, Ordering::Release);
}

/// Both legs of a winding stand at half and move against each other, so the winding sees the wish and both upper gates are filled in each period.
pub fn halves(q: &Power) -> [f32; 4] {
    if !q.on {
        return [0.0; 4];
    }
    [0.5 + 0.5 * q.a, 0.5 - 0.5 * q.a, 0.5 + 0.5 * q.b, 0.5 - 0.5 * q.b]
}

/// To be called by the interrupt of timer 1. All legs stay low for 1.2 us after the top at least. A number that comes later does no harm:
/// that leg goes high at the time of the period before.
pub fn hand_over(p: &Peripherals) {
    p.TIM1.sr().write(|w| unsafe { w.bits(!1) });
    if p.TIM1.cr1().read().bits() & 1 << 4 == 0 {
        return; // counts up: this was the bottom
    }
    let set = &DUTY[WHICH.load(Ordering::Acquire)];
    for i in 0..4 {
        // leg 0 hangs on channel 4
        p.TIM8.ccr(3 - i).write(|w| unsafe { w.bits(set[i].load(Ordering::Relaxed) as u32) });
        p.TIM4.ccr(3 - i).write(|w| unsafe { w.bits(set[4 + i].load(Ordering::Relaxed) as u32) });
        p.TIM1.ccr(3 - i).write(|w| unsafe { w.bits(set[8 + i].load(Ordering::Relaxed) as u32) });
        p.TIM3.ccr(3 - i).write(|w| unsafe { w.bits(set[12 + i].load(Ordering::Relaxed) as u32) });
    }
}

// --- converters ----------------------------------------------------------------------------------------------------

/// Numbers of the five converters, written by the memory unit. First 48 V and the four home switches, then motor 4, 24 V and brakes, motor 3 and both temperatures,
/// motor 2, motor 1.
const PLACES: usize = 5 + 4 + 4 + 2 + 2;
static mut NUMBERS: [u16; PLACES] = [0; PLACES];

/// Starts the converters. The interrupt of the first one comes when all are done.
pub fn converters(p: &Peripherals, core: &mut cortex_m::Peripherals) {
    // a quarter of the clock: 40 MHz
    p.ADC12_COMMON.ccr().write(|w| unsafe { w.bits(3 << 16) });
    p.ADC345_COMMON.ccr().write(|w| unsafe { w.bits(3 << 16) });
    let base = &raw mut NUMBERS as *mut u16;
    macro_rules! converter {
        ($adc:expr, $dma:expr, $mux:expr, $request:expr, $from:expr, $inputs:expr) => {{
            let (a, inputs) = (&$adc, $inputs);
            a.cr().write(|w| unsafe { w.bits(0) });
            a.cr().write(|w| unsafe { w.bits(1 << 28) }); // its supply
            cortex_m::asm::delay(CLOCK / 1_000_000 * 30);
            a.cr().write(|w| unsafe { w.bits(1 << 28 | 1 << 31) }); // measures its own error
            while a.cr().read().bits() & 1 << 31 != 0 {}
            cortex_m::asm::delay(100);
            a.isr().write(|w| unsafe { w.bits(1) });
            a.cr().write(|w| unsafe { w.bits(1 << 28 | 1) });
            while a.isr().read().bits() & 1 == 0 {}
            // 12.5 steps to take the voltage in, 12.5 to convert it: 0.63 us
            a.smpr1().write(|w| unsafe { w.bits(0x1249_2492) });
            a.smpr2().write(|w| unsafe { w.bits(0x0249_2492) });
            // memory unit without end, started by the second trigger line of timer 1
            a.cfgr().write(|w| unsafe { w.bits(0b11 | 10 << 5 | 1 << 10 | 1 << 12) });
            let list = |from: usize, n: usize, first: u32| {
                (0..n).fold(0u32, |m, i| m | (*inputs.get(from + i).unwrap_or(&0) as u32) << (first + 6 * i as u32))
            };
            a.sqr1().write(|w| unsafe { w.bits(inputs.len() as u32 - 1 | list(0, 4, 6)) });
            a.sqr2().write(|w| unsafe { w.bits(list(4, 5, 0)) });
            p.DMAMUX.ccr($mux).write(|w| unsafe { w.bits($request) });
            let c = $dma;
            c.par().write(|w| unsafe { w.bits(a.dr().as_ptr() as u32) });
            c.mar().write(|w| unsafe { w.bits(base.add($from) as u32) });
            c.ndtr().write(|w| unsafe { w.bits(inputs.len() as u32) });
            // 16 bits both ways, round and round, high priority
            c.cr().write(|w| unsafe { w.bits(1 << 8 | 1 << 10 | 1 << 7 | 1 << 5 | 3 << 12) });
            c.cr().modify(|r, w| unsafe { w.bits(r.bits() | 1) });
        }};
    }
    // inputs after table 12 of the data sheet DS12288
    converter!(p.ADC1, p.DMA1.ch1(), 0, 5, 0, [4u8, 6, 7, 9, 3]);
    converter!(p.ADC2, p.DMA1.ch2(), 1, 36, 5, [5u8, 11, 17, 13]);
    converter!(p.ADC3, p.DMA1.ch3(), 2, 37, 9, [4u8, 6, 5, 14]);
    converter!(p.ADC4, p.DMA1.ch4(), 3, 38, 13, [12u8, 13]);
    converter!(p.ADC5, p.DMA1.ch5(), 4, 39, 15, [7u8, 8]);
    p.DMA1.ch1().cr().modify(|r, w| unsafe { w.bits(r.bits() | 2) }); // interrupt when the list is done
    p.DMA1.ifcr().write(|w| unsafe { w.bits(0xF_FFFF) });
    unsafe {
        core.NVIC.set_priority(Interrupt::DMA1_CH1, WORK);
        cortex_m::peripheral::NVIC::unmask(Interrupt::DMA1_CH1);
    }
    macro_rules! go {
        ($($a:expr),*) => { $( $a.cr().modify(|r, w| unsafe { w.bits(r.bits() & !0x8000_003F | 1 << 2) }); )* };
    }
    go!(p.ADC1, p.ADC2, p.ADC3, p.ADC4, p.ADC5);
}

/// Everything that is measured in a period.
pub fn measure(p: &Peripherals, count: [i32; AXES]) -> Raw {
    p.DMA1.ifcr().write(|w| unsafe { w.bits(0xF) });
    let n = unsafe { read_volatile(&raw const NUMBERS) };
    Raw {
        amp: [[n[15], n[16]], [n[13], n[14]], [n[9], n[10]], [n[5], n[6]]],
        bus: n[0],
        aux: n[7],
        brakes: n[8],
        home: [n[1], n[2], n[3], n[4]],
        hot: [n[11], n[12]],
        count,
        trip: trips(p),
    }
}

// --- encoders ------------------------------------------------------------------------------------------------------

pub struct Encoders {
    count: [i32; AXES],
}

impl Encoders {
    pub fn new(p: &Peripherals) -> Self {
        macro_rules! counter {
            ($t:expr) => {{
                let t = &$t;
                t.arr().write(|w| unsafe { w.bits(0xFFFF_FFFF) });
                // both inputs, a filter of 8 steps of the clock: 50 ns
                t.ccmr1_input().write(|w| unsafe { w.bits(1 | 3 << 4 | 1 << 8 | 3 << 12) });
                t.smcr().write(|w| unsafe { w.bits(3) }); // counts every edge of both
                t.cr1().write(|w| unsafe { w.bits(1) });
            }};
        }
        counter!(p.TIM5);
        counter!(p.TIM20);
        counter!(p.TIM2);
        set(A, &[0, 1], Mode::Other(2));
        set(E, &[2, 3], Mode::Other(6));
        set(D, &[3, 4], Mode::Other(2));
        set(B, &[5, 7], Mode::Other(11));
        // the low power timer counts edges too: clock of the bus, both edges, filter of 4 steps
        let l = &p.LPTIMER1;
        l.cfgr().write(|w| unsafe { w.bits(1 << 24 | 2 << 1 | 2 << 3) });
        l.cr().write(|w| unsafe { w.bits(1) });
        l.arr().write(|w| unsafe { w.bits(0xFFFF) });
        while l.isr().read().bits() & 1 << 4 == 0 {}
        l.cr().write(|w| unsafe { w.bits(1 | 1 << 2) });
        Encoders { count: [0; AXES] }
    }

    pub fn read(&mut self, p: &Peripherals) -> [i32; AXES] {
        // its counter runs with another clock: only two equal numbers count
        let l = || p.LPTIMER1.cnt().read().bits() as u16;
        let (mut a, mut b) = (l(), l());
        while a != b {
            (a, b) = (b, l());
        }
        let now = [p.TIM5.cnt().read().bits(), p.TIM20.cnt().read().bits(), p.TIM2.cnt().read().bits(), a as u32];
        for (c, n) in self.count.iter_mut().zip(now) {
            *c = longer(*c, n as u16);
        }
        self.count
    }
}

// --- network chip --------------------------------------------------------------------------------------------------

/// The serial port to the network chip, 20 MHz.
pub struct Spi;

impl Spi {
    pub fn new(p: &Peripherals) -> Self {
        p.SPI3.cr2().write(|w| unsafe { w.bits(7 << 8 | 1 << 12) }); // 8 bits
        p.SPI3.cr1().write(|w| unsafe { w.bits(1 << 2 | 2 << 3 | 1 << 8 | 1 << 9) }); // clock through 8, we select by hand
        p.SPI3.cr1().modify(|r, w| unsafe { w.bits(r.bits() | 1 << 6) });
        Spi
    }
}

impl Wire for Spi {
    fn swap(&mut self, data: &mut [u8]) {
        let p = unsafe { Peripherals::steal() };
        let (s, at) = (&p.SPI3, p.SPI3.dr().as_ptr() as *mut u8);
        put(D, 0, false);
        cortex_m::asm::delay(8);
        for b in data {
            unsafe { write_volatile(at, *b) };
            while s.sr().read().bits() & 1 == 0 {}
            *b = unsafe { read_volatile(at) };
        }
        while s.sr().read().bits() & 1 << 7 != 0 {}
        put(D, 0, true);
        cortex_m::asm::delay(16); // 100 ns between two orders
    }
}

/// The two wires to the memory of the network chip.
pub struct Wires;

impl Two for Wires {
    fn clock(&mut self, high: bool) {
        put(D, 7, high);
    }

    fn data(&mut self, high: bool) {
        put(D, 6, high);
    }

    fn sees(&mut self) -> bool {
        D.read(Port::IDR) & 1 << 6 != 0
    }

    fn wait(&mut self) {
        cortex_m::asm::delay(CLOCK / 1_000_000 * 5 / 2);
    }
}

/// The common clock of the line: the network chip pulls its wire high every 4 ms.
pub fn common_clock(p: &Peripherals, core: &mut cortex_m::Peripherals) {
    p.SYSCFG.exticr2().modify(|r, w| unsafe { w.bits(r.bits() & !0xF0 | 3 << 4) }); // line 5 from port D
    p.EXTI.rtsr1().modify(|r, w| unsafe { w.bits(r.bits() | 1 << 5) });
    p.EXTI.imr1().modify(|r, w| unsafe { w.bits(r.bits() | 1 << 5) });
    unsafe {
        core.NVIC.set_priority(Interrupt::EXTI9_5, WORK);
        cortex_m::peripheral::NVIC::unmask(Interrupt::EXTI9_5);
    }
}

pub fn clock_seen(p: &Peripherals) {
    p.EXTI.pr1().write(|w| unsafe { w.bits(1 << 5) });
}

// --- the rest ------------------------------------------------------------------------------------------------------

/// Starts the chip again after 5 ms without a sign of life. Its reset lets go of all pins, and resistors switch everything off.
pub fn watchdog(p: &Peripherals) {
    p.IWDG.kr().write(|w| unsafe { w.bits(0xCCCC) });
    p.IWDG.kr().write(|w| unsafe { w.bits(0x5555) });
    p.IWDG.pr().write(|w| unsafe { w.bits(0) }); // 32 kHz / 4
    p.IWDG.rlr().write(|w| unsafe { w.bits(40) });
    alive(p);
}

pub fn alive(p: &Peripherals) {
    p.IWDG.kr().write(|w| unsafe { w.bits(0xAAAA) });
}

/// A number that no other chip has, folded into 32 bits.
pub fn serial() -> u32 {
    (0..3).fold(0, |v: u32, i| v.rotate_left(11) ^ unsafe { read_volatile((0x1FFF_7590 as *const u32).add(i)) })
}

/// Values for the test stand, at places that loader.json knows.
pub mod stand {
    use super::*;

    /// 1 when a program runs and, on the test stand, when its measurements are done.
    pub const READY: usize = 0;
    pub const COUNT: usize = 32;
    const AT: *mut u32 = 0x2000_0000 as *mut u32;

    pub fn put(place: usize, v: u32) {
        assert!(place < COUNT);
        unsafe { write_volatile(AT.add(place), v) };
    }

    pub fn clear() {
        (0..COUNT).for_each(|i| put(i, 0));
    }
}
