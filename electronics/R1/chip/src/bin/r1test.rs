//! Program for the test stand. It drives every output and hears it on an input through the load card, then leaves the results in the memory and says "ready".
//! Which pad is joined to which stands in load_card.csv. It takes about 1.3 s.
#![no_std]
#![no_main]

use cortex_m_rt::entry;
use r1_chip::{
    Converter, Peripherals, Registers, Serial, alive, clock, clocks, converter_12v, currents, lamps, pins, shunts,
    stand, timers, watchdog,
};
use r1_core::analog;
use r1_core::board::Sample;
use r1_core::{ANALOG, CURRENTS};

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        cortex_m::asm::nop();
    }
}

struct Stand {
    p: Peripherals,
    core: cortex_m::Peripherals,
    registers: Registers,
    converter: Converter,
}

impl Stand {
    /// Lets time pass with the bridges held, and gives the mean of the last 16 ms.
    fn hold(&mut self, bridges: u16, ms: u32) -> Sample {
        let (mut sum, mut mean) = ([0u32; ANALOG], Sample::NONE);
        for t in 0..ms.max(16) {
            while !self.core.SYST.has_wrapped() {
                self.converter.work(&self.p);
            }
            let s = self.converter.sample(self.registers.exchange(&self.p, bridges));
            if t + 16 >= ms.max(16) {
                sum.iter_mut().zip(s.analog).for_each(|(a, v)| *a += v);
            }
            mean = s;
            alive(&self.p);
        }
        mean.analog = sum.map(|v| v / 16);
        mean
    }
}

/// Current of the six outputs: the first four end in the shunts of AI7 to AI10, the others in 200 Ohm on the load card, seen by AI5 and AI6.
fn six(s: &Sample) -> [u32; CURRENTS] {
    let mv = |i: usize| analog::millivolts(s.analog[i], s.supply);
    core::array::from_fn(|k| if k < 4 { analog::microamps(mv(6 + k)) } else { mv(k) * 1000 / 200 })
}

#[entry]
fn main() -> ! {
    let p = unsafe { Peripherals::steal() };
    let mut core = cortex_m::Peripherals::take().unwrap();
    stand::clear();
    clocks(&p);
    pins(&p);
    timers(&p);
    let mut registers = Registers::new(&p);
    registers.exchange(&p, 0);
    registers.enable(&p);
    let converter = Converter::new(&p);
    let mut serial = Serial::new(&p);
    watchdog(&p, 200);
    clock(&mut core);
    let mut t = Stand { p, core, registers, converter };

    t.hold(0, 50);
    converter_12v(&t.p, true);
    shunts(&t.p, 0b1111 << 6);
    currents(&t.p, &[4000; CURRENTS], 3300);
    t.hold(0, 100);

    // one half of a bridge after the other: only its own input may answer
    let (mut halves, mut inputs, mut last) = (0u32, !0u32, Sample::NONE);
    for h in 0..16 {
        let s = t.hold(1 << h, 30);
        // the load card of board M: S1A to L2B on DI1 to DI12, L3A to L4B on AI1 to AI4
        let analog =
            (0..4).fold(0u32, |m, i| m | u32::from(analog::millivolts(s.analog[i], s.supply) > 3000) << (12 + i));
        if (s.inputs & 0xFFF | analog) == 1 << h {
            halves |= 1 << h;
        }
        // the load card of board N: S1A to S4B on every eighth input
        if h < 8 {
            inputs &= !(s.inputs ^ (0x0101_0101 << h));
        }
        last = s;
    }
    stand::put(stand::HALVES, halves);
    stand::put(stand::INPUTS, inputs);
    let low = six(&last);

    currents(&t.p, &[20_000; CURRENTS], last.supply);
    let s = t.hold(0, 450);
    let high = six(&s);
    for (k, (a, b)) in low.into_iter().zip(high).enumerate() {
        stand::put(stand::LOW + k, a);
        stand::put(stand::HIGH + k, b);
    }
    stand::put(stand::LOW_LEAST, low.into_iter().min().unwrap_or(0));
    stand::put(stand::LOW_MOST, low.into_iter().max().unwrap_or(0));
    stand::put(stand::HIGH_LEAST, high.into_iter().min().unwrap_or(0));
    stand::put(stand::HIGH_MOST, high.into_iter().max().unwrap_or(0));
    stand::put(stand::SUPPLY, s.supply);
    (0..3).for_each(|i| stand::put(stand::FEEDS + i, s.feeds[i]));
    stand::put(stand::VACUUM, analog::millivolts(s.vacuum, s.supply));

    // without the shunts the currents lift their pins up to the end of the scale
    shunts(&t.p, 0);
    let s = t.hold(0, 60);
    let open: [u32; 4] = core::array::from_fn(|i| analog::millivolts(s.analog[6 + i], s.supply));
    open.iter().enumerate().for_each(|(i, v)| stand::put(stand::OPEN + i, *v));
    stand::put(stand::OPEN_LEAST, open.into_iter().min().unwrap_or(0));
    currents(&t.p, &[0; CURRENTS], s.supply);

    // the line hears itself
    let word: [u8; 32] = core::array::from_fn(|i| (i as u8).wrapping_mul(73) ^ 0x55);
    serial.clear();
    serial.send(&t.p, &word, true, || {});
    stand::put(stand::ECHO, word.iter().zip(&serial.got[..serial.n]).filter(|(a, b)| a == b).count() as u32);
    // from now on the driver stays on and rests, so that the stand can measure A and B
    t.p.GPIOA.bsrr().write(|w| w.bs12().set_bit());
    t.p.GPIOA.moder().modify(|_, w| unsafe { w.moder12().bits(1) });
    lamps(&t.p, true, true);
    stand::put(stand::READY, 1);
    loop {
        t.hold(0, 100);
    }
}
