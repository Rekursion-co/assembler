//! Registers of the STM32G031G8 on the drive boards A15 and M36. Never run on a chip.
//!
//! | Pin | A15, A15L | A15G, M20F | M20G | M36 |
//! |---|---|---|---|---|
//! | PA0, PA1 | currents of two phases, 0.2 V for 1 A around 1.2 V | same | same | same |
//! | PA2, PA3 | Hall sensors of the shaft | same | same | same |
//! | PA4 to PA6, PB7 | Hall sensors of the rod | PA4 ready, PA5 in position, PA6 direction (M20F: 0.1 mm only) | PA6 polarity | PA4 to PA6 solder bridges |
//! | PA11 | place wanted | start | | RUN |
//! | PA12 | voltage of the bridges, 1/21 | same | same | same |
//! | PB4 | place back, pulses | | | one pulse each turn |
//! | PA8, PB3, PB6 | upper transistors, timer 1 | same | same | same |
//! | PA7, PB0, PB1 | lower transistors, timer 1 | same | same | same |
//! | PC14 | low: more than 5.7 A, the timer switches off by itself | same | same | same |
//!
//! Timer 1 counts up and down in 31.25 us. The lower transistors are on around its zero, and every second zero starts the converter: there the shunts carry the currents.
//! New pulse widths come into force at the next such zero, 62.5 us later. `../program.mjs` counts with the same delay.
#![no_std]

use core::cell::RefCell;
use core::ptr::{addr_of_mut, read_volatile, write_volatile};

use cortex_m::interrupt::Mutex;
use drive_core::{BRIDGES, Bench, Cal, Counts, FULL, Fast, Input, Order, SETS, Set, Slow, State, TURNS, Why, learn};
use g031::chip::{Interrupt, NVIC_PRIO_BITS, interrupt};
use g031::{Peripherals, alive, clocks, converter, four, mover, put, store, two, watchdog};

pub const MHZ: u32 = 64;
/// Steps of `Fast` for one of `Slow`.
const EACH: u32 = 16;
/// The bench writes this number into the last value (loader.json) when the motor may turn and the rod may run to both of its stops.
const LEARN: u32 = 0x4C45_4152;
const ORDER: *mut u32 = 0x2000_00FC as *mut u32;
/// Label roller: um from one label to the next. The bench writes it before the order. 0 is the length of settings.csv.
const LABEL: *mut u32 = 0x2000_00F8 as *mut u32;
/// Shorter and longer ones do not go through the head.
const LABELS: core::ops::RangeInclusive<u32> = 5_000..=60_000;

/// What stands at one of the pins that differ.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Wires {
    /// Current that says the place, pulses that say it back.
    Place,
    /// Start and direction in, ready and in position out.
    Grip,
    /// The supply in either polarity.
    Gear,
    /// Run in, one pulse each turn out.
    Fan,
}

/// Numbers of one round of the converter, in the order of the channels.
const MOST: usize = 11;
static mut RAW: [u16; MOST] = [0; MOST];

struct Run {
    fast: Fast,
    cal: Cal,
    set: Set,
    ticks: u32,
    trip: bool,
    /// Steps of the clock that the longest `Fast` took. 4,000 are there.
    longest: u32,
}

static RUN: Mutex<RefCell<Option<Run>>> = Mutex::new(RefCell::new(None));

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    cortex_m::interrupt::disable();
    bridges(&unsafe { Peripherals::steal() }, false);
    // the watchdog starts the chip again
    loop {
        cortex_m::asm::nop();
    }
}

fn raw(n: usize) -> i32 {
    i32::from(unsafe { read_volatile((&raw const RAW).cast::<u16>().add(n)) })
}

/// The converter goes through the channels upwards: two currents, two sensors, four of the rod if they are there, temperature, input, supply.
#[derive(Clone, Copy)]
struct Place {
    rods: bool,
}

impl Place {
    fn count(self) -> usize {
        if self.rods { MOST } else { MOST - 4 }
    }

    fn counts(self) -> Counts {
        Counts { ia: raw(0), ib: raw(1), ha: raw(2), hb: raw(3), supply: raw(self.count() - 1) }
    }

    fn rods(self) -> [i32; 4] {
        if self.rods { core::array::from_fn(|k| raw(4 + k)) } else { [2048; 4] }
    }

    fn input(self) -> i32 {
        raw(self.count() - 2)
    }

    /// Degrees, from two numbers of the maker at 30 and 130 C and 3.0 V (ST DS12992).
    fn warm(self) -> i32 {
        let made = |at: usize| i32::from(unsafe { read_volatile(at as *const u16) });
        let (a, b) = (made(0x1FFF_75A8), made(0x1FFF_75CA));
        30 + (raw(self.count() - 3) * 11 / 10 - a) * 100 / (b - a).max(1)
    }

    fn vm(self) -> i32 {
        (raw(self.count() - 1) * 17326) >> 10
    }
}

fn wires(p: &Peripherals, kind: Wires) {
    let rods = kind == Wires::Place;
    let free = match kind {
        Wires::Place => [(4, 3), (5, 3), (6, 3)],
        Wires::Grip => [(4, 1), (5, 1), (6, 0)],
        Wires::Gear => [(4, 3), (5, 3), (6, 0)],
        Wires::Fan => [(4, 0), (5, 0), (6, 0)],
    };
    let (a, b, c) = (&p.GPIOA, &p.GPIOB, &p.GPIOC);
    unsafe {
        a.afrl().modify(|r, w| w.bits(four(r.bits(), &[(7, 2)])));
        a.afrh().modify(|r, w| w.bits(four(r.bits(), &[(8, 2)])));
        b.afrl().modify(|r, w| w.bits(four(r.bits(), &[(0, 2), (1, 2), (3, 1), (4, 1), (6, 1)])));
        c.afrh().modify(|r, w| w.bits(four(r.bits(), &[(14, 2)])));
        // PC14 has no resistor on the board, and the solder bridges have none
        c.pupdr().modify(|r, w| w.bits(two(r.bits(), &[(14, 1)])));
        if kind == Wires::Fan {
            a.pupdr().modify(|r, w| w.bits(two(r.bits(), &[(4, 1), (5, 1), (6, 1)])));
        }
        a.moder().modify(|r, w| w.bits(two(r.bits(), &[(0, 3), (1, 3), (2, 3), (3, 3), (7, 2), (8, 2), (11, 3), (12, 3)])));
        a.moder().modify(|r, w| w.bits(two(r.bits(), &free)));
        b.moder().modify(|r, w| w.bits(two(r.bits(), &[(0, 2), (1, 2), (3, 2), (4, if rods { 2 } else { 1 }), (6, 2), (7, 3)])));
        c.moder().modify(|r, w| w.bits(two(r.bits(), &[(14, 2)])));
    }
}

/// Timer 1 for the bridges. Both transistors of a bridge are off for 0.3 us at each change, and the driver adds its own time.
fn timer(p: &Peripherals) {
    let t = &p.TIM1;
    unsafe {
        t.cr1().write(|w| w.bits(0b01 << 5 | 1 << 7)); // up and down, limit from a shadow
        t.psc().write(|w| w.bits(0));
        t.arr().write(|w| w.bits(FULL as u32));
        t.rcr().write(|w| w.bits(3)); // new values and the converter at every second zero
        t.ccmr1_output().write(|w| w.bits(0b111 << 4 | 1 << 3 | 0b111 << 12 | 1 << 11)); // the upper transistor is on above the compare value
        t.ccmr2_output().write(|w| w.bits(0b111 << 4 | 1 << 3));
        t.ccer().write(|w| w.bits(0b0101_0101_0101)); // three pairs, all active high
        t.cr2().write(|w| w.bits(0b0010 << 20)); // the update goes to the converter
        t.af2().write(|w| w.bits(1)); // the pin of the second break
        // dead time 20 steps, idle pins stay driven low, second break: low, four equal looks
        t.bdtr().write(|w| w.bits(20 | 1 << 10 | 1 << 11 | 2 << 20 | 1 << 24));
        duty(p, [FULL / 2; 3]);
        t.egr().write(|w| w.bits(1));
        t.sr().write(|w| w.bits(0));
        t.cr1().modify(|_, w| w.cen().set_bit());
    }
}

fn duty(p: &Peripherals, d: [i32; 3]) {
    for (k, v) in d.into_iter().enumerate() {
        p.TIM1.ccr(k).write(|w| unsafe { w.bits((FULL - v) as u32) });
    }
}

fn bridges(p: &Peripherals, on: bool) {
    p.TIM1.bdtr().modify(|_, w| w.moe().bit(on));
}

/// The comparator has switched off since the last look.
fn tripped(p: &Peripherals) -> bool {
    let hit = p.TIM1.sr().read().bits() & 1 << 8 != 0;
    if hit {
        p.TIM1.sr().write(|w| unsafe { w.bits(!(1 << 8)) });
    }
    hit
}

/// Pulses of 64 us at PB4 say the place. Two filters on the board make a voltage of them.
fn pulses(p: &Peripherals) {
    let t = &p.TIM3;
    unsafe {
        t.arr().write(|w| w.bits(4095));
        t.ccmr1_output().modify(|_, w| w.oc1m().bits(6).oc1pe().set_bit());
    }
    t.ccer().modify(|_, w| w.cc1e().set_bit());
    t.cr1().modify(|_, w| w.cen().set_bit());
}

/// The converter follows timer 1, the memory mover fills RAW. 11 numbers take 16 us, the two currents come first, within 0.9 us after the zero.
fn measure(p: &Peripherals, place: Place) {
    let a = &p.ADC;
    a.ccr().modify(|_, w| w.tsen().set_bit());
    cortex_m::asm::delay(MHZ * 150);
    let list = 0b1111 | u32::from(place.rods) * (0b111 << 4 | 1 << 11) | 1 << 12 | 1 << 15 | 1 << 16;
    a.smpr().modify(|r, w| unsafe { w.bits(r.bits() & 0xFF | 1 << (8 + 12)) }); // the temperature needs 5 us
    a.isr().write(|w| w.ccrdy().clear_bit_by_one());
    a.chselr0().write(|w| unsafe { w.bits(list) });
    while a.isr().read().ccrdy().bit_is_clear() {}
    a.cfgr1().modify(|_, w| unsafe { w.dmaen().set_bit().dmacfg().set_bit().ovrmod().set_bit().extsel().bits(0).exten().bits(1) });
    mover(p, addr_of_mut!(RAW).cast(), place.count(), true);
    let c = p.DMA1.ch(0);
    c.cr().modify(|_, w| w.en().clear_bit());
    c.cr().modify(|_, w| w.tcie().set_bit());
    c.cr().modify(|_, w| w.en().set_bit());
    a.cr().modify(|_, w| w.adstart().set_bit());
}

/// Waits for the next round of the converter, without the interrupt.
fn round(p: &Peripherals) {
    while p.DMA1.isr().read().bits() & 2 == 0 {}
    p.DMA1.ifcr().write(|w| unsafe { w.bits(2) });
}

#[interrupt]
fn DMA1_CHANNEL1() {
    let began = cortex_m::peripheral::SYST::get_current();
    let p = unsafe { Peripherals::steal() };
    p.DMA1.ifcr().write(|w| unsafe { w.bits(2) });
    cortex_m::interrupt::free(|cs| {
        if let Some(r) = RUN.borrow(cs).borrow_mut().as_mut() {
            let c = Place { rods: r.set.rods != 0 }.counts();
            let was = r.fast.on;
            let d = r.fast.step(&r.cal, &r.set, &c);
            if tripped(&p) {
                r.trip = true;
            }
            duty(&p, d);
            // after a trip the bridges stay off until the slow part has seen it and has paused
            if !r.fast.on || r.trip {
                bridges(&p, false);
            } else if was {
                bridges(&p, true);
            }
            r.ticks += 1;
            r.longest = r.longest.max(began.wrapping_sub(cortex_m::peripheral::SYST::get_current()) & 0xFF_FFFF);
        }
    });
}

/// The page before the last one: the place when the supply went off. One line of 8 bytes for each time, 255 times until it is wiped.
mod place {
    use super::*;

    const PAGE: u32 = 30;
    const AT: u32 = 0x0800_0000 + PAGE * 2048;
    const LINES: u32 = 256;

    fn line(n: u32) -> (u32, u32) {
        let at = (AT + 8 * n) as *const u32;
        unsafe { (read_volatile(at), read_volatile(at.add(1))) }
    }

    pub fn free() -> u32 {
        (0..LINES).find(|n| line(*n) == (u32::MAX, u32::MAX)).unwrap_or(LINES)
    }

    /// The last line, if nobody has read it before.
    pub fn read() -> Option<i32> {
        let (a, b) = line(free().checked_sub(1)?);
        (b == !a).then_some(a as i32)
    }

    fn open(p: &Peripherals) {
        p.FLASH.keyr().write(|x| unsafe { x.bits(0x4567_0123) });
        p.FLASH.keyr().write(|x| unsafe { x.bits(0xCDEF_89AB) });
        wait(p);
    }

    fn wait(p: &Peripherals) {
        while p.FLASH.sr().read().bits() & (1 << 16 | 1 << 18) != 0 {}
    }

    /// 0.1 ms. The capacitors last for 2 ms.
    fn set(p: &Peripherals, n: u32, a: u32, b: u32) {
        if n >= LINES {
            return;
        }
        open(p);
        p.FLASH.cr().modify(|_, x| x.pg().set_bit());
        let at = (AT + 8 * n) as *mut u32;
        unsafe {
            write_volatile(at, a);
            write_volatile(at.add(1), b);
        }
        wait(p);
        p.FLASH.cr().modify(|_, x| x.pg().clear_bit().lock().set_bit());
    }

    pub fn write(p: &Peripherals, v: i32) {
        set(p, free(), v as u32, !(v as u32));
    }

    /// The last line is no longer true: zeros may be written over everything.
    pub fn void(p: &Peripherals) {
        if let Some(n) = free().checked_sub(1) {
            set(p, n, 0, 0);
        }
    }

    /// 40 ms, before anything moves.
    pub fn wipe(p: &Peripherals) {
        open(p);
        p.FLASH.cr().modify(|_, x| unsafe { x.per().set_bit().pnb().bits(PAGE as u16) });
        p.FLASH.cr().modify(|_, x| x.strt().set_bit());
        wait(p);
        p.FLASH.cr().modify(|_, x| x.per().clear_bit().lock().set_bit());
    }
}

/// What the board learned on the bench, as words of the last page.
mod kept {
    use super::*;

    const WORDS: usize = 10 + 2 * TURNS;

    pub fn read() -> Option<Cal> {
        let w = store::read::<WORDS>()?;
        let i = |k: usize| w[k] as i32;
        let mut cal = Cal { ha0: i(0), hb0: i(1), m: [i(2), i(3), i(4), i(5)], home: i(6), turns: i(7), swap: w[8] != 0, label: i(9), ..Cal::PLAIN };
        for (n, row) in cal.tab.iter_mut().enumerate() {
            let (a, b) = (w[10 + 2 * n], w[11 + 2 * n]);
            *row = [a as i16, (a >> 16) as i16, b as i16, (b >> 16) as i16];
        }
        Some(cal)
    }

    pub fn write(p: &Peripherals, c: &Cal) -> bool {
        let mut w = [0; WORDS];
        let head = [c.ha0, c.hb0, c.m[0], c.m[1], c.m[2], c.m[3], c.home, c.turns, i32::from(c.swap), c.label];
        w.iter_mut().zip(head).for_each(|(a, b)| *a = b as u32);
        for (n, r) in c.tab.iter().enumerate() {
            let pair = |a: i16, b: i16| u32::from(a as u16) | u32::from(b as u16) << 16;
            (w[10 + 2 * n], w[11 + 2 * n]) = (pair(r[0], r[1]), pair(r[2], r[3]));
        }
        store::write(p, &w)
    }
}

struct Stand<'a> {
    p: &'a Peripherals,
    place: Place,
}

impl Bench for Stand<'_> {
    fn tick(&mut self, f: &mut Fast, cal: &Cal, set: &Set) {
        round(self.p);
        alive(self.p);
        let d = f.step(cal, set, &self.place.counts());
        duty(self.p, d);
        // after a trip the bridges stay off: the motor does not follow and the board finds a fault
        if tripped(self.p) {
            put(6, 1);
        }
        bridges(self.p, f.on && unsafe { read_volatile((0x2000_0000 as *const u32).add(6)) } == 0);
    }

    fn halls(&mut self) -> (i32, i32) {
        (raw(2), raw(3))
    }

    fn rods(&mut self) -> [i32; 4] {
        self.place.rods()
    }

    fn vm(&mut self) -> i32 {
        self.place.vm()
    }
}

fn asked() -> bool {
    unsafe { read_volatile(ORDER) == LEARN }
}

/// The current amplifiers at rest: mean of 256 looks. Far from the middle one of them is broken.
fn zero(p: &Peripherals) -> Option<(i32, i32)> {
    let (mut a, mut b) = (0, 0);
    for _ in 0..256 {
        round(p);
        (a, b) = (a + raw(0), b + raw(1));
    }
    let good = |v: i32| (v - 1489).abs() < 120;
    (good(a / 256) && good(b / 256)).then_some((a / 256, b / 256))
}

/// Clock, pins, bridges off, converter. What the program for work and the one for the test stand share.
fn begin(p: &Peripherals, kind: Wires) -> Place {
    clocks(p, MHZ);
    p.SYSCFG.cfgr1().modify(|r, w| unsafe { w.bits(r.bits() | 1 << 9 | 1 << 10) });
    let place = Place { rods: kind == Wires::Place };
    wires(p, kind);
    timer(p);
    converter(p, MHZ, 1, 2); // 32 MHz, 7.5 + 12.5 clocks
    measure(p, place);
    place
}

/// The three solder bridges of the M36, closed is 1.
fn soldered(p: &Peripherals) -> usize {
    (!p.GPIOA.idr().read().bits() >> 4 & 7) as usize
}

/// The program for work. Without a name it is a pump or a fan, and the solder bridges say which.
///
/// Values for the bench, at the start of the memory: 0 runs, 1 state, 2 why, 3 place in um, 4 what it learned (1 done, 16 + a fault), 5 longest step, 6 trip while it learned.
pub fn work(name: Option<&str>) -> ! {
    let p = unsafe { Peripherals::steal() };
    let mut core = cortex_m::Peripherals::take().unwrap();
    (0..7).for_each(|k| put(k, 0));
    unsafe {
        write_volatile(ORDER, 0);
        write_volatile(LABEL, 0);
    }
    let kind = match name {
        Some("a15g" | "m20f") => Wires::Grip,
        Some("m20g") => Wires::Gear,
        Some(_) => Wires::Place,
        None => Wires::Fan,
    };
    let place = begin(&p, kind);
    core.SYST.set_clock_source(cortex_m::peripheral::syst::SystClkSource::Core);
    core.SYST.set_reload(0xFF_FFFF);
    core.SYST.clear_current();
    core.SYST.enable_counter();
    watchdog(&p, 200);
    cortex_m::asm::delay(MHZ * 5_000);
    let set = match name {
        Some(n) => SETS.iter().find(|s| s.0 == n).map(|s| s.1),
        None => BRIDGES[soldered(&p)].map(|k| SETS[k as usize].1),
    };
    let (Some(set), Some(zero)) = (set, zero(&p)) else { broken(&p) };
    if place::free() > 200 && place::read().is_none() {
        place::wipe(&p);
    }
    put(0, 1); // the test stand loads this program last and wants to know that it runs
    let cal = loop {
        alive(&p);
        if asked() {
            unsafe { write_volatile(ORDER, 0) };
            put(4, 0);
            put(6, 0);
            let mut stand = Stand { p: &p, place };
            let got = learn(&set, &mut stand, false, zero);
            let got = if matches!(got, Err(drive_core::Fault::Wires)) { learn(&set, &mut stand, true, zero) } else { got };
            bridges(&p, false);
            alive(&p);
            let long = unsafe { read_volatile(LABEL) };
            let label = if set.kind == 3 && LABELS.contains(&long) { long as i32 } else { 0 };
            match got {
                Ok(cal) if kept::write(&p, &Cal { label, ..cal }) => put(4, 1),
                Ok(_) => put(4, 16),
                Err(e) => put(4, 16 + e as u32),
            }
            place::wipe(&p);
        }
        if let Some(cal) = kept::read() {
            break cal;
        }
        round(&p);
    };
    // where does it stand?
    let mut slow = Slow::default();
    let mut fast = Fast::default();
    (fast.oa, fast.ob) = zero;
    round(&p);
    slow.wake(&mut fast, &cal, &set, raw(2), raw(3), &place.rods(), place::read());
    place::void(&p);
    if kind == Wires::Place {
        pulses(&p);
    }
    let all = |f: &mut dyn FnMut(&mut Run)| {
        cortex_m::interrupt::free(|cs| {
            if let Some(r) = RUN.borrow(cs).borrow_mut().as_mut() {
                f(r)
            }
        });
    };
    let table = cal.clone();
    cortex_m::interrupt::free(|cs| RUN.borrow(cs).replace(Some(Run { fast, cal, set, ticks: 0, trip: false, longest: 0 })));
    unsafe {
        core.NVIC.set_priority(Interrupt::DMA1_CHANNEL1, 1 << (8 - NVIC_PRIO_BITS));
        cortex_m::peripheral::NVIC::unmask(Interrupt::DMA1_CHANNEL1);
    }
    let mut written = false;
    loop {
        // 1 ms. Meanwhile the place goes into the flash as soon as the supply is gone
        let (mut now, mut trip) = (fast, false);
        loop {
            let (mut due, mut save) = (false, None);
            all(&mut |r| {
                due = r.ticks >= EACH;
                save = r.fast.saved;
                if due {
                    r.ticks -= EACH;
                    (now, trip) = (r.fast, r.trip);
                    put(5, r.longest);
                }
            });
            if let (Some(v), false) = (save, written) {
                place::write(&p, v);
                written = true;
            }
            if due {
                break;
            }
        }
        alive(&p);
        let i = Input { vm: place.vm(), ua: input(kind, place.input()), warm: place.warm(), trip, rods: place.rods(), flip: flip(&p, kind) };
        let o: Order = slow.step(&now, &table, &set, &i);
        all(&mut |r| {
            r.fast.take(&o);
            if !o.on {
                r.trip = false;
            }
        });
        if o.forget && written {
            // the supply came back before the chip went off
            place::void(&p);
            written = false;
            if place::free() > 250 && slow.state == State::Rest {
                place::wipe(&p);
            }
        }
        tell(&p, kind, &slow, &now);
        put(1, slow.state as u32);
        put(2, slow.why as u32);
        put(3, table.place(&set, now.turn, now.est) as u32);
        if asked() && slow.state != State::Go {
            // learn again: with an empty page after the next start
            cortex_m::peripheral::NVIC::mask(Interrupt::DMA1_CHANNEL1);
            bridges(&p, false);
            store::write(&p, &[0u32; 1]);
            cortex_m::peripheral::SCB::sys_reset();
        }
    }
}

/// uA at the wire of the A15 (120 Ohm), mV at the wires of the others.
fn input(kind: Wires, v: i32) -> i32 {
    match kind {
        Wires::Place => (v * 6875) >> 10,
        Wires::Grip | Wires::Gear => (v * 6325) >> 10,
        Wires::Fan => (v * 9075) >> 10,
    }
}

fn flip(p: &Peripherals, kind: Wires) -> bool {
    match kind {
        Wires::Grip => p.GPIOA.idr().read().bits() >> 6 & 1 == 1,
        Wires::Gear => p.GPIOA.idr().read().bits() >> 6 & 1 == 0,
        _ => false,
    }
}

fn tell(p: &Peripherals, kind: Wires, s: &Slow, f: &Fast) {
    let pin = |n: u32, on: bool| 1 << (n + if on { 0 } else { 16 });
    match kind {
        Wires::Place => _ = p.TIM3.ccr1().write(|w| unsafe { w.bits(s.out as u32) }),
        Wires::Grip => _ = p.GPIOA.bsrr().write(|w| unsafe { w.bits(pin(4, s.out & 1 != 0) | pin(5, s.out & 2 != 0)) }),
        Wires::Fan => _ = p.GPIOB.bsrr().write(|w| unsafe { w.bits(pin(4, f.est >> 31 == 1)) }),
        Wires::Gear => {}
    }
}

/// Nothing moves on a board with a broken amplifier, or with solder bridges that mean nothing. The bench reads why.
fn broken(p: &Peripherals) -> ! {
    put(1, State::Dead as u32);
    put(2, Why::Sensor as u32);
    loop {
        alive(p);
    }
}

/// For the test stand: one board without its motor. The bridges run for a moment, and nothing may flow.
pub fn test() -> ! {
    let p = unsafe { Peripherals::steal() };
    (0..16).for_each(|k| put(k, 0));
    let place = begin(&p, Wires::Place);
    watchdog(&p, 500);
    cortex_m::asm::delay(MHZ * 20_000);
    alive(&p);
    let mut sum = [0i32; MOST];
    for _ in 0..256 {
        round(&p);
        sum.iter_mut().enumerate().for_each(|(k, s)| *s += raw(k));
    }
    let mean = sum.map(|s| (s / 256) as u32);
    put(2, place.vm() as u32);
    put(3, mean[0]);
    put(4, mean[1]);
    put(5, mean[2]);
    put(6, mean[3]);
    (0..4).for_each(|k| put(7 + k, mean[4 + k]));
    put(11, place.warm() as u32);
    // a transistor that is always on lets the other one of its bridge carry a short circuit: the comparator sees it
    let mut trips = 0;
    let mut most = 0;
    for k in 0..3 {
        for high in [100, 900] {
            let mut d = [FULL / 2; 3];
            d[k] = high;
            tripped(&p);
            duty(&p, d);
            bridges(&p, true);
            for _ in 0..16 {
                round(&p);
                most = most.max((raw(0) - mean[0] as i32).abs()).max((raw(1) - mean[1] as i32).abs());
            }
            bridges(&p, false);
            trips += u32::from(tripped(&p));
            alive(&p);
        }
    }
    put(12, trips);
    put(13, most as u32);
    // the comparator at rest: its wire is high
    put(14, p.GPIOC.idr().read().bits() >> 14 & 1);
    // the supply of the chip, from its own reference. The converter works without the timer for it
    p.ADC.cr().modify(|_, w| w.adstp().set_bit());
    while p.ADC.cr().read().adstart().bit_is_set() {}
    p.ADC.cfgr1().modify(|_, w| unsafe { w.exten().bits(0).dmaen().clear_bit() });
    put(1, g031::supply(&p));
    // the solder bridges of an M36 come last: before this the pins belong to the sensors of the rod
    unsafe {
        p.GPIOA.pupdr().modify(|r, w| w.bits(two(r.bits(), &[(4, 1), (5, 1), (6, 1)])));
        p.GPIOA.moder().modify(|r, w| w.bits(two(r.bits(), &[(4, 0), (5, 0), (6, 0)])));
    }
    cortex_m::asm::delay(MHZ * 100);
    put(15, soldered(&p) as u32);
    put(0, 1);
    loop {
        alive(&p);
    }
}
