//! Program of the force button F1 for work, variant 222 N.
#![no_std]
#![no_main]

use coil_core::button::VARIANTS;
use cortex_m_rt::entry;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    // the watchdog starts the chip again after 0.2 s
    loop {
        cortex_m::asm::nop();
    }
}

#[entry]
fn main() -> ! {
    coil_chip::button(VARIANTS[1])
}
