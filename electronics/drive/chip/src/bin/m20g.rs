//! Program of the board A15 for the gear motor M20G.
#![no_std]
#![no_main]

#[cortex_m_rt::entry]
fn main() -> ! {
    drive_chip::work(Some("m20g"))
}
