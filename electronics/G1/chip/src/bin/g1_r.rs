//! Program for work of G1, the receiver, output on when the beam is broken.
#![no_std]
#![no_main]

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        cortex_m::asm::nop(); // the watchdog starts the chip again
    }
}

#[cortex_m_rt::entry]
fn main() -> ! {
    g1_chip::work(g1_core::Variant::Receiver)
}
