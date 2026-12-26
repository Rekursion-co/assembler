//! Program of the metal switch I1 for the test stand: supply, both coils, output on and off. Then it says "ready".
#![no_std]
#![no_main]

use coil_chip::{Board, Unit, alive, clock, now, stand, test, watchdog};
use cortex_m_rt::entry;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        cortex_m::asm::nop();
    }
}

#[entry]
fn main() -> ! {
    let mut core = cortex_m::Peripherals::take().unwrap();
    stand::clear();
    let mut u = Unit::new(Board::Metal);
    clock(&mut core);
    watchdog(&u, 200);
    test(&mut u);
    for (on, place) in [(true, stand::OUT_ON), (false, stand::OUT_OFF)] {
        u.switch(on);
        let start = now();
        while now().wrapping_sub(start) < 5 {}
        stand::put(place, u.out_mv());
    }
    stand::put(stand::READY, 1);
    loop {
        u.lamp(now() % 200 < 100);
        alive(&u);
    }
}
