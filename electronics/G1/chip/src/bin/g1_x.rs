//! Program for work of G1, the gate that looks at a surface, output on when it is near.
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
    g1_chip::work(g1_core::Variant::Surface)
}
