//! Program of the calibrator card C1 for the test stand. The load card joins its outputs to its inputs, see ../load_card.csv. It takes about 1.5 s.
#![no_std]
#![no_main]

use c1_chip::{
    Converters, Look, Peripherals, Scale, Serial, Wire, alive, clock, clocks, lamps, pins, stand, switch, watchdog,
};
use c1_core::card::{Card, FRESH};
use cortex_m_rt::entry;
use sense::{FRAME, Frame};

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        cortex_m::asm::nop();
    }
}

struct Stand {
    p: Peripherals,
    core: cortex_m::Peripherals,
    look: Look,
    scale: Scale,
    converters: Converters,
    card: Card,
    now: u32,
}

impl Stand {
    fn run(&mut self, ms: u32) {
        for _ in 0..ms {
            while !self.core.SYST.has_wrapped() {
                self.converters.work(&self.p, &mut self.card);
            }
            self.now += 1;
            self.card.tick(self.look.seen(&self.p, self.now, &mut self.scale));
            switch(&self.p, &self.card.want);
            alive(&self.p);
        }
    }

    /// The driver of RS485 as a switch: A high and B low, or the other way round. Its input is the pin of the transmitter.
    fn line(&mut self, high: bool) -> u32 {
        self.p.GPIOA.bsrr().write(|w| if high { w.bs9().set_bit() } else { w.br9().set_bit() });
        self.run(2);
        let (b, c) = (self.p.GPIOB.idr().read().bits(), self.p.GPIOC.idr().read().bits());
        c >> 6 & 3 | (b & 1) << 2 // scale A, scale B, scale Z
    }
}

#[entry]
fn main() -> ! {
    let p = unsafe { Peripherals::steal() };
    let mut core = cortex_m::Peripherals::take().unwrap();
    stand::clear();
    clocks(&p);
    pins(&p);
    let (look, scale, converters) = (Look::new(&p), Scale::new(&p), Converters::new(&p));
    let mut wire = Wire::new(&p);
    let mut serial = Serial::new(&p);
    watchdog(&p, 200);
    clock(&mut core);
    let mut t = Stand { p, core, look, scale, converters, card: Card::new(Some(FRESH)), now: 0 };

    // the nest at 5 V: contact 3 hangs on contact 1 over 1 kOhm
    t.card.feed(1);
    t.run(450);
    stand::put(stand::SUPPLY, t.look.supply(&t.p));
    stand::put(stand::FEED, t.card.seen.feed);
    stand::put(stand::NEST_5, t.card.seen.nest);
    stand::put(stand::OUT, t.card.out as u32);
    stand::put(stand::BRIDGE_1, t.card.bridge[0] as u32);
    stand::put(stand::BRIDGE_2, t.card.bridge[1] as u32);
    // at 24 V: contact 5 hangs on contact 1 over 2.2 kOhm
    t.card.feed(2);
    t.run(450);
    stand::put(stand::NEST_24, t.card.seen.nest);
    stand::put(stand::RING, t.card.ring as u32);
    stand::put(stand::SHUNT, t.card.shunt as u32);
    // the general output feeds both inputs
    t.run(5);
    let off = t.card.seen;
    t.card.output(true);
    t.run(30);
    let on = t.card.seen;
    let mut inputs = u32::from(!off.x1 && !off.x2) | u32::from(on.x1 && on.x2) << 1 | u32::from(t.card.high) << 2;
    stand::put(stand::FAULTS, t.card.faults().into());
    t.card.output(false);
    t.card.feed(0);
    t.run(20);

    // both lines hear themselves
    let word: [u8; 32] = core::array::from_fn(|i| (i as u8).wrapping_mul(73) ^ 0x55);
    serial.clear();
    serial.send(&t.p, &word, true, || {});
    stand::put(stand::LINE, word.iter().zip(&serial.got[..serial.n]).filter(|(a, b)| a == b).count() as u32);
    let f = Frame::new(1, &word[..20]);
    let (mut sent, mut got) = ([0; FRAME], 0);
    let n = f.send(&mut sent);
    wire.say(&t.p, &f);
    t.p.USART2.cr1().modify(|_, w| w.re().set_bit()); // here it has to hear itself
    let start = t.now;
    while t.now - start < 15 {
        // the DMA has the bytes: they are counted when the sending is over
        wire.work(&t.p, |_| {});
        if t.core.SYST.has_wrapped() {
            t.now += 1;
            alive(&t.p);
        }
    }
    let heard = Wire::memory();
    (0..n).for_each(|i| got += u32::from(heard[i] == sent[i]));
    stand::put(stand::ECHO, got);

    // the pin of the transmitter becomes a plain output and the driver stays on: A and B drive the inputs of the scale
    t.p.GPIOA.moder().modify(|_, w| unsafe { w.moder9().bits(1).moder12().bits(1) });
    t.p.GPIOA.bsrr().write(|w| w.bs12().set_bit());
    // A goes to A and Z, B to B
    inputs |= u32::from(t.line(true) == 0b101) << 3 | u32::from(t.line(false) == 0b010) << 4;
    inputs |= (t.p.GPIOA.idr().read().bits() >> 2 & 1) << 5; // CAL rests high
    stand::put(stand::INPUTS, inputs);
    t.line(true); // the stand measures A and B now
    lamps(&t.p, true, true);
    stand::put(stand::READY, 1);
    loop {
        t.run(100);
    }
}
