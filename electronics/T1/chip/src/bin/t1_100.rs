//! Program for work of T100: 65 to 135 mm.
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
    t1_chip::work(100)
}
