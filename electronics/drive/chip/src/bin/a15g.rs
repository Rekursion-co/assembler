//! Program of the board A15 for the gripper A15G.
#![no_std]
#![no_main]

#[cortex_m_rt::entry]
fn main() -> ! {
    drive_chip::work(Some("a15g"))
}
