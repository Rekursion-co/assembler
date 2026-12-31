//! Program of the board A15 for the actuator A15, 30 mm.
#![no_std]
#![no_main]

#[cortex_m_rt::entry]
fn main() -> ! {
    drive_chip::work(Some("a15"))
}
