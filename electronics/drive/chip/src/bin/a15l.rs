//! Program of the board A15 for the actuator A15L, 10 mm.
#![no_std]
#![no_main]

#[cortex_m_rt::entry]
fn main() -> ! {
    drive_chip::work(Some("a15l"))
}
