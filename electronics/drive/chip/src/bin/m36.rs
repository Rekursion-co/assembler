//! Program of the board M36 for all pumps and fans: its solder bridges say which one it is.
#![no_std]
#![no_main]

#[cortex_m_rt::entry]
fn main() -> ! {
    drive_chip::work(None)
}
