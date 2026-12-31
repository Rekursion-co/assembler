//! Program for the test stand, the same for all boards of both panels: supplies, zero of the currents, Hall sensors, a short trial of the bridges without a motor. It takes 0.1 s.
//! What the stand expects of each kind stands in tests.csv of A15 and M36.
#![no_std]
#![no_main]

#[cortex_m_rt::entry]
fn main() -> ! {
    drive_chip::test()
}
