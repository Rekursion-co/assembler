//! Program of the board A15 for the label roller M20F, on a strip stuffed as for the gripper.
#![no_std]
#![no_main]

#[cortex_m_rt::entry]
fn main() -> ! {
    drive_chip::work(Some("m20f"))
}
