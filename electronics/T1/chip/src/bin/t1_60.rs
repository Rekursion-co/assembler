//! Program for work of T60: 35 to 85 mm.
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
    t1_chip::work(60)
}
