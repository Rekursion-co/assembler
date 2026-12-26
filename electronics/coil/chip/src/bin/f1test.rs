//! Program of the force button F1 for the test stand: supply and both coils under the cap. Then it says "ready" and shows 2.5 V at its output.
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
    let mut u = Unit::new(Board::Force);
    clock(&mut core);
    watchdog(&u, 200);
    test(&mut u);
    u.show(2_500_000);
    stand::put(stand::READY, 1);
    loop {
        u.lamp(now() % 200 < 100);
        alive(&u);
    }
}
