//! Program of the card C1 in the gauge cell: probe, shake sensor and wrist sensor. Everything runs in one loop, also while an answer is sent.
#![no_std]
#![no_main]

use c1_chip::gauge::{self, Pairs, Pulses, Wires};
use c1_chip::{Peripherals, Serial, alive, clock, clocks, lamps, pins, stand, watchdog};
use cortex_m_rt::entry;
use gauge_core::Card;
use gauge_core::bus::{LONGEST, Then, frame};

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    // the watchdog starts the chip again after 0.2 s. The control program sees that the readings stand still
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
    gauge::pins(&p);
    let mut card = Card::new(gauge::read());
    let mut pairs = Pairs::new(&p, &card);
    let mut wires = Wires::default();
    let mut pulses = Pulses::new(&p);
    let mut serial = Serial::new(&p);
    let mut answer = [0u8; LONGEST];
    let (mut now, mut heard, mut turn) = (0u32, 0u32, 0u8);
    watchdog(&p, 200);
    clock(&mut core);
    stand::put(stand::READY, 1); // the test stand loads this program last and wants to know that it runs

    // one job in each call, so the line is looked at often enough: its unit holds 0.7 ms
    let mut always = |card: &mut Card, now: &mut u32, heard: u32| {
        if core.SYST.has_wrapped() {
            *now = now.wrapping_add(1);
            card.tick(*now);
            lamps(&p, *now % 1000 < 100 || now.wrapping_sub(heard) < 1000, card.probe.touched());
            alive(&p);
        }
        turn = (turn + 1) % 4;
        match turn {
            0 => pairs.work(&p, card, *now),
            1 => pulses.work(&p, card, *now),
            _ => wires.work(&p, card, *now),
        }
    };

    loop {
        always(&mut card, &mut now, heard);
        if !serial.work(&p) {
            continue;
        }
        let then = frame(&mut card, &serial.got[..serial.n], &mut answer);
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
            gauge::write(&p, &card.fixed);
        }
    }
}
