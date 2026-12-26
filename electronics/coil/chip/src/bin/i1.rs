//! Program of the metal switch I1 for work.
#![no_std]
#![no_main]

use coil_chip::{Board, Pace, Unit, Wire, alive, clock, now, stand, store, watchdog};
use coil_core::metal::{PERIOD, Switch};
use cortex_m_rt::entry;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    // the watchdog starts the chip again after 0.2 s, and in its reset the output is off
    loop {
        cortex_m::asm::nop();
    }
}

#[entry]
fn main() -> ! {
    let mut core = cortex_m::Peripherals::take().unwrap();
    stand::clear();
    let unit = Unit::new(Board::Metal);
    clock(&mut core);
    let mut s = Switch::new(unit, store::read());
    let mut wire = Wire::new(&s.chip, s.kept.table);
    let mut pace = Pace::new(&s.chip);
    watchdog(&s.chip, 200);
    stand::put(stand::READY, 1); // the test stand loads this program last and wants to know that it runs
    loop {
        pace.wait(&s.chip, PERIOD);
        let on = s.step(s.chip.out_mv() > 10_000);
        s.chip.switch(on);
        // steady: metal. Ten flashes a second: overload. Two a second: no table or no limits yet
        s.chip.lamp(if s.overloaded() {
            now() % 100 < 50
        } else if s.ready() {
            on
        } else {
            now() % 500 < 50
        });
        s.chip.look();
        wire.work(&mut s, |s| &s.chip);
        alive(&s.chip);
    }
}
