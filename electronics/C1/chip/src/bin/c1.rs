//! Program of the calibrator card C1 for work. Everything runs in one loop, also while an answer is sent.
#![no_std]
#![no_main]

use c1_chip::{
    Converters, Look, Peripherals, Scale, Serial, Wire, alive, clock, clocks, lamps, pins, stand, store, switch,
    watchdog,
};
use c1_core::bus::{Bus, LONGEST, Then};
use c1_core::card::Card;
use cortex_m_rt::entry;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    // the watchdog starts the chip again after 0.2 s, and its reset switches the nest off
    loop {
        cortex_m::asm::nop();
    }
}

#[entry]
fn main() -> ! {
    let p = unsafe { Peripherals::steal() };
    let mut core = cortex_m::Peripherals::take().unwrap();
    stand::clear();
    clocks(&p);
    pins(&p);
    let look = Look::new(&p);
    let mut scale = Scale::new(&p);
    let mut converters = Converters::new(&p);
    let mut wire = Wire::new(&p);
    let mut serial = Serial::new(&p);
    let mut card = Card::new(store::read());
    let mut bus = Bus::default();
    let mut answer = [0u8; LONGEST];
    let (mut now, mut heard) = (0u32, 0u32);
    watchdog(&p, 200);
    clock(&mut core);
    stand::put(stand::READY, 1); // the test stand loads this program last and wants to know that it runs

    let mut always = |card: &mut Card, now: &mut u32, heard: u32| {
        converters.work(&p, card);
        wire.work(&p, |b| card.job.heard(b));
        if !core.SYST.has_wrapped() {
            return;
        }
        *now = now.wrapping_add(1);
        card.tick(look.seen(&p, *now, &mut scale));
        card.work();
        if let Some(f) = card.job.say() {
            wire.say(&p, &f);
        }
        switch(&p, &card.want);
        lamps(&p, *now % 1000 < 100 || now.wrapping_sub(heard) < 1000, card.job.state == 1);
        alive(&p);
    };

    loop {
        always(&mut card, &mut now, heard);
        if !serial.work(&p) {
            continue;
        }
        let then = bus.frame(&mut card, &serial.got[..serial.n], &mut answer);
        serial.clear();
        let (n, keep) = match then {
            Then::Nothing => continue,
            Then::Answer(n) => (n, false),
            Then::Keep(n) => (n, true),
        };
        heard = now;
        serial.send(&p, &answer[..n], false, || always(&mut card, &mut now, heard));
        if keep {
            alive(&p);
            store::write(&p, &card.fixed);
        }
    }
}
