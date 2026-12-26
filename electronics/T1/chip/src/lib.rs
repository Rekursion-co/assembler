//! Registers of the STM32G031G8 in the distance sensor T1. Never run on a chip.
//!
//! | Pin | What |
//! |---|---|
//! | PA8 | clock of the image chip, 1 MHz, timer 1 |
//! | PC6 | start of the image chip: it collects light while this is high and for 6 clocks more |
//! | PA0 | its picture, 0.6 V when dark, one pixel for each clock |
//! | PA6 | lamp on |
//! | PA1 | thermometer |
//! | PA15, PB3, PB5 | converter for the output: chosen when low, clock, data |
//! | PB6 | wire CAL |
//! | PB7 | small lamp: sees something |
#![no_std]

use core::ptr::{addr_of_mut, read_volatile, write_volatile};

use g031::{Clock, Peripherals, Wire, channel, clocks, converter, four, mover, once, put, store, two};
use sense::{Table, answer};
use t1_core::{Camera, Kept, Memory, PIXELS, Seen, T1, variant, warmth};

pub const MHZ: u32 = 64;
/// Clocks from the end of the start pulse to the first pixel: S13131 data sheet, 14th edge. One conversion later it is in the memory.
const BEFORE: u32 = 13;
/// Clocks for one whole line.
const LINE: u32 = 1552;

pub struct Eye<'a> {
    pub p: &'a Peripherals,
    /// Steps of a pixel without light, 0.3 to 0.9 V.
    pub zero: u16,
}

pub fn pins(p: &Peripherals) {
    p.GPIOA.bsrr().write(|w| w.bs15().set_bit());
    p.GPIOA.afrh().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(8, 2)])) });
    p.GPIOB.afrl().modify(|r, w| unsafe { w.bits(four(r.bits(), &[(3, 0), (5, 0)])) });
    p.GPIOA.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(0, 3), (1, 3), (6, 1), (8, 2), (15, 1)])) });
    p.GPIOB.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(3, 2), (5, 2), (7, 1)])) });
    p.GPIOC.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(6, 1)])) });
    // 1 MHz: the clock is high in the first half of a period. In the last eighth the picture has settled: compare 4 starts the converter there
    let t = &p.TIM1;
    unsafe {
        t.arr().write(|w| w.bits(MHZ - 1));
        t.ccr1().write(|w| w.bits(MHZ / 2));
        t.ccr4().write(|w| w.bits(MHZ * 7 / 8));
        t.ccmr1_output().modify(|_, w| w.oc1m().bits(6).oc1pe().set_bit());
        t.ccmr2_output().modify(|_, w| w.oc4m().bits(7).oc4pe().set_bit()); // mode 7: rises at the value
    }
    t.ccer().modify(|_, w| w.cc1e().set_bit().cc4e().set_bit());
    t.bdtr().modify(|_, w| w.moe().set_bit());
    t.cr1().modify(|_, w| w.cen().set_bit());
    // converter for the output: 8 MHz, 8 bits, taken at the falling edge
    p.SPI1.cr2().write(|w| unsafe { w.ds().bits(7).frxth().set_bit() });
    p.SPI1.cr1().write(|w| unsafe {
        w.mstr().set_bit().br().bits(2).cpha().set_bit().ssm().set_bit().ssi().set_bit().spe().set_bit()
    });
}

/// Waits for the start of so many periods of the clock.
fn periods(p: &Peripherals, n: u32) {
    for _ in 0..n {
        p.TIM1.sr().modify(|_, w| w.uif().clear_bit());
        while p.TIM1.sr().read().uif().bit_is_clear() {}
    }
}

impl<'a> Eye<'a> {
    /// Takes one picture in the dark to learn the zero of the chip. In 20 us the light of a room adds almost nothing.
    pub fn new(p: &'a Peripherals, picture: &mut [i16; PIXELS]) -> Eye<'a> {
        let mut eye = Eye { p, zero: 0 };
        eye.whole(20, false, picture);
        eye.zero = (picture.iter().map(|v| i32::from(*v)).sum::<i32>() / PIXELS as i32) as u16;
        eye
    }

    /// One picture straight into its place.
    fn whole(&mut self, exposure: u32, light: bool, picture: &mut [i16; PIXELS]) {
        self.empty();
        self.start(picture.as_mut_ptr() as *mut u16, PIXELS, false);
        self.collect(exposure, light);
        self.p.ADC.cr().modify(|_, w| w.adstart().set_bit());
        while self.p.DMA1.isr().read().bits() & 2 == 0 {}
        self.stop();
    }

    fn lamp(&self, on: bool) {
        self.p.GPIOA.bsrr().write(|w| if on { w.bs6().set_bit() } else { w.br6().set_bit() });
    }

    /// Collects light for so many microseconds, then waits until the first pixel is next. Nothing may interrupt this: the program uses no interrupts.
    fn collect(&mut self, us: u32, light: bool) {
        // one line in the dark first, so that nothing is left in the pixels
        let port = &self.p.GPIOC;
        periods(self.p, 1);
        port.bsrr().write(|w| w.bs6().set_bit());
        self.lamp(light);
        periods(self.p, us);
        self.lamp(false);
        port.bsrr().write(|w| w.br6().set_bit());
        periods(self.p, BEFORE);
    }

    fn start(&mut self, to: *mut u16, n: usize, round: bool) {
        channel(self.p, 0, false);
        let a = &self.p.ADC;
        // compare 4 of timer 1 starts each conversion, at its rising edge
        a.cfgr1().modify(|_, w| unsafe { w.exten().bits(1).extsel().bits(1).dmaen().set_bit().dmacfg().bit(round) });
        mover(self.p, to, n, round);
    }

    fn stop(&mut self) {
        let a = &self.p.ADC;
        a.cr().modify(|_, w| w.adstp().set_bit());
        while a.cr().read().adstp().bit_is_set() {}
        a.cfgr1().modify(|_, w| unsafe { w.exten().bits(0).dmaen().clear_bit() });
        self.p.DMA1.ch(0).cr().modify(|_, w| w.en().clear_bit());
    }

    /// One whole line without a picture: empties the pixels.
    fn empty(&mut self) {
        self.collect(10, false);
        periods(self.p, LINE);
    }
}

const PART: usize = 32;
static mut RING: [u16; 2 * PART] = [0; 2 * PART];

impl Camera for Eye<'_> {
    fn shoot(&mut self, exposure: u32, picture: &mut [i16; PIXELS]) -> u16 {
        self.whole(exposure, true, picture);
        let top = picture.iter().map(|v| *v as u16).max().unwrap_or(0);
        periods(self.p, 16);
        // the one without comes in parts and is taken off at once: the memory holds only one picture
        let ring = addr_of_mut!(RING) as *mut u16;
        self.start(ring, 2 * PART, true);
        self.collect(exposure, false);
        self.p.ADC.cr().modify(|_, w| w.adstart().set_bit());
        for (k, part) in picture.chunks_mut(PART).enumerate() {
            let flag = if k % 2 == 0 { 4 } else { 2 }; // half full, full
            while self.p.DMA1.isr().read().bits() & flag == 0 {}
            self.p.DMA1.ifcr().write(|w| unsafe { w.bits(flag) });
            for (i, v) in part.iter_mut().enumerate() {
                *v -= unsafe { read_volatile(ring.add(i + k % 2 * PART)) } as i16;
            }
        }
        self.stop();
        g031::alive(self.p);
        top.saturating_sub(self.zero)
    }

    fn temperature(&mut self) -> i16 {
        warmth(once(self.p, 1))
    }
}

pub struct Page<'a> {
    pub p: &'a Peripherals,
}

const WORDS: usize = store::TABLE + 1;

impl Memory for Page<'_> {
    fn chip(&self) -> [u8; 12] {
        g031::number()
    }

    fn read(&self) -> Option<Kept> {
        let w = store::read::<WORDS>()?;
        Some(Kept { table: store::table(&w), temperature: w[store::TABLE] as i16 })
    }

    fn write(&mut self, kept: &Kept) -> bool {
        let mut w = [0; WORDS];
        store::put(&kept.table, &mut w);
        w[store::TABLE] = kept.temperature as u32;
        store::write(self.p, &w)
    }
}

/// Shows a number at both outputs: DAC8551, 24 bits, the first eight are zero.
pub fn show(p: &Peripherals, code: u16) {
    p.GPIOA.bsrr().write(|w| w.br15().set_bit());
    let [high, low] = code.to_be_bytes();
    for b in [0, high, low] {
        while p.SPI1.sr().read().txe().bit_is_clear() {}
        unsafe { write_volatile(p.SPI1.dr().as_ptr() as *mut u8, b) };
    }
    while p.SPI1.sr().read().txe().bit_is_clear() {}
    while p.SPI1.sr().read().bsy().bit_is_set() {}
    p.GPIOA.bsrr().write(|w| w.bs15().set_bit());
}

pub fn small_lamp(p: &Peripherals, on: bool) {
    p.GPIOB.bsrr().write(|w| if on { w.bs7().set_bit() } else { w.br7().set_bit() });
}

/// Everything on, output at zero.
pub fn begin(p: &Peripherals) {
    clocks(p, MHZ);
    pins(p);
    show(p, 0);
    converter(p, MHZ, 1, 1); // 32 MHz, 3.5 clocks to sample: 0.5 us for a number
}

/// The program for work. `number`: range of the cell that sits on the board.
pub fn work(number: u8) -> ! {
    let p = unsafe { Peripherals::steal() };
    let mut core = cortex_m::Peripherals::take().unwrap();
    put(0, 0);
    begin(&p);
    let mut clock = Clock::new(&mut core, MHZ);
    let mut wire = Wire::new(&p, MHZ);
    static mut PICTURE: [i16; PIXELS] = [0; PIXELS];
    let picture = unsafe { &mut *addr_of_mut!(PICTURE) }; // this function runs once and never ends
    let eye = Eye::new(&p, picture);
    let mut t = T1::new(eye, Page { p: &p }, variant(number).unwrap(), picture);
    let (mut now, mut new) = (t.kept.table, Table::default());
    let mut held = 0;
    g031::watchdog(&p, 1500);
    put(0, 1); // the test stand loads this program last and wants to know that it runs
    loop {
        let ms = clock.now();
        if let Some(q) = wire.work(&p, ms) {
            let a = answer(&mut t, &mut now, &mut new, &q);
            if q.command == 7 {
                held = ms;
            }
            wire.send(&p, &a, || ());
        }
        if t.held() && ms.wrapping_sub(held) > 10_000 {
            t.release();
        }
        let seen = t.step();
        show(&p, t.code(seen));
        small_lamp(&p, matches!(seen, Seen::Value(_)));
        g031::alive(&p);
    }
}
