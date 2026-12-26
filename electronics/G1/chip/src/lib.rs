//! Registers of the STM32G031G8 in the light gate G1. Never run on a chip.
//!
//! | Pin | What |
//! |---|---|
//! | PA0 | light at the eye, 100 kOhm |
//! | PA1 | the output wire through 100 and 22 kOhm, as a digital input that takes 5 V |
//! | PA7 | lamp on, timer 3 |
//! | PB4 | output on |
//! | PB6 | wire CAL |
//! | PB7 | small lamp |
#![no_std]

use core::ptr::{addr_of_mut, read_volatile};

use g1_core::{FLASH, Front, G1, Guard, Kept, Memory, PERIOD, Variant, WINDOW};
use g031::{Clock, Peripherals, Wire, channel, clocks, converter, four, mover, once, put, store, two};
use sense::{Table, answer};

/// One window has 7680 clocks. At 32 MHz the search for the flash would take most of them.
pub const MHZ: u32 = 64;

static mut RING: [u16; 2 * WINDOW] = [0; 2 * WINDOW];

/// The eye. The converter fills two windows one after the other without a pause.
pub struct Eye<'a> {
    pub p: &'a Peripherals,
    second: bool,
    warm: i16,
}

pub fn pins(p: &Peripherals) {
    p.GPIOA.afrl().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(7, 1)])) });
    p.GPIOA.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(0, 3), (1, 0), (7, 2)])) });
    p.GPIOB.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(4, 1), (7, 1)])) });
    // the pins of USB-C pull PB4 ... down by themselves until this is said
    p.SYSCFG.cfgr1().modify(|r, w| unsafe { w.bits(r.bits() | 1 << 9 | 1 << 10) });
}

/// 5 us of light every 120 us.
pub fn lamp(p: &Peripherals, on: bool) {
    let t = &p.TIM3;
    unsafe {
        t.psc().write(|w| w.bits(0));
        t.arr().write(|w| w.bits(MHZ * PERIOD - 1));
        t.ccr2().write(|w| w.bits(if on { MHZ * FLASH } else { 0 }));
        t.ccmr1_output().modify(|_, w| w.oc2m().bits(6).oc2pe().set_bit());
    }
    t.ccer().modify(|_, w| w.cc2e().set_bit());
    t.cr1().modify(|_, w| w.cen().set_bit());
}

impl<'a> Eye<'a> {
    pub fn new(p: &'a Peripherals) -> Eye<'a> {
        // temperature of the chip, two numbers of the maker at 30 and 130 C and 3.0 V (ST DS12992)
        p.ADC.ccr().modify(|_, w| w.tsen().set_bit());
        cortex_m::asm::delay(MHZ * 150);
        let made = |at: usize| i32::from(unsafe { read_volatile(at as *const u16) });
        let (a, b) = (made(0x1FFF_75A8), made(0x1FFF_75CA));
        let now = i32::from(once(p, 12)) * g031::supply(p) as i32 / 3000;
        let warm = 300 + (now - a) * 1000 / (b - a).max(1);
        channel(p, 0, false);
        p.ADC.cfgr1().modify(|_, w| w.cont().set_bit().ovrmod().set_bit().dmaen().set_bit().dmacfg().set_bit());
        mover(p, addr_of_mut!(RING) as *mut u16, 2 * WINDOW, true);
        p.ADC.cr().modify(|_, w| w.adstart().set_bit());
        Eye { p, second: false, warm: warm.clamp(-400, 1250) as i16 }
    }
}

impl Front for Eye<'_> {
    fn window(&mut self) -> [u16; WINDOW] {
        let flag = if self.second { 2 } else { 4 }; // full, half full
        while self.p.DMA1.isr().read().bits() & flag == 0 {}
        self.p.DMA1.ifcr().write(|w| unsafe { w.bits(flag) });
        let from = (addr_of_mut!(RING) as *const u16).wrapping_add(if self.second { WINDOW } else { 0 });
        self.second = !self.second;
        g031::alive(self.p);
        core::array::from_fn(|i| unsafe { read_volatile(from.add(i)) })
    }

    /// Of the chip when it started. It is warmer than the air by its own heat.
    fn temperature(&mut self) -> i16 {
        self.warm
    }
}

pub struct Page<'a> {
    pub p: &'a Peripherals,
}

const WORDS: usize = store::TABLE + 2;

impl Memory for Page<'_> {
    fn chip(&self) -> [u8; 12] {
        g031::number()
    }

    fn read(&self) -> Option<Kept> {
        let w = store::read::<WORDS>()?;
        Some(Kept { table: store::table(&w), on: w[store::TABLE] as i32, off: w[store::TABLE + 1] as i32 })
    }

    fn write(&mut self, kept: &Kept) -> bool {
        let mut w = [0; WORDS];
        store::put(&kept.table, &mut w);
        (w[store::TABLE], w[store::TABLE + 1]) = (kept.on as u32, kept.off as u32);
        store::write(self.p, &w)
    }
}

pub fn output(p: &Peripherals, on: bool) {
    p.GPIOB.bsrr().write(|w| if on { w.bs4().set_bit() } else { w.br4().set_bit() });
}

/// The output wire is above 5 V.
pub fn high(p: &Peripherals) -> bool {
    p.GPIOA.idr().read().bits() & 2 != 0
}

pub fn small_lamp(p: &Peripherals, on: bool) {
    p.GPIOB.bsrr().write(|w| if on { w.bs7().set_bit() } else { w.br7().set_bit() });
}

/// Everything on, output off.
pub fn begin(p: &Peripherals) {
    clocks(p, MHZ);
    pins(p);
    converter(p, MHZ, 2, 4); // 16 MHz, 19.5 + 12.5 clocks: a number every 2 us
}

/// The program for work.
pub fn work(variant: Variant) -> ! {
    let p = unsafe { Peripherals::steal() };
    let mut core = cortex_m::Peripherals::take().unwrap();
    put(0, 0);
    begin(&p);
    let mut clock = Clock::new(&mut core, MHZ);
    let mut wire = Wire::new(&p, MHZ);
    lamp(&p, variant != Variant::Receiver);
    g031::watchdog(&p, 500);
    let mut g = G1::new(Eye::new(&p), Page { p: &p }, variant);
    let (mut now, mut new) = (g.kept.table, Table::default());
    let mut guard = Guard::default();
    // the first windows after the start are not whole
    (0..8).for_each(|_| _ = g.step());
    put(0, 1); // the test stand loads this program last and wants to know that it runs
    loop {
        let want = g.step();
        if variant == Variant::Sender {
            g.front.window(); // it has nothing to look at, but the guard counts windows
        }
        let on = guard.step(want, high(&p));
        output(&p, on);
        small_lamp(&p, if variant == Variant::Sender { want } else { g.light });
        if let Some(q) = wire.work(&p, clock.now()) {
            let a = answer(&mut g, &mut now, &mut new, &q);
            // the sender comes to the test with an empty page: a table of two points says that it is tested
            wire.send(&p, &a, || g031::alive(&p));
        }
    }
}
