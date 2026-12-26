//! Program for the test stand, the same for all three kinds: supply, output on and off, light at the eye with the lamp off and on. It takes about 0.1 s.
//! A receiver sees no lamp and a sender has no eye: what the stand expects of each stands in tests.csv.
#![no_std]
#![no_main]

use g1_chip::{Eye, begin, high, lamp, output, small_lamp};
use g1_core::{Beat, Front};
use g031::{Peripherals, alive, put, supply, watchdog};

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        cortex_m::asm::nop();
    }
}

#[cortex_m_rt::entry]
fn main() -> ! {
    let p = unsafe { Peripherals::steal() };
    (0..16).for_each(|i| put(i, 0));
    begin(&p);
    watchdog(&p, 1000);
    cortex_m::asm::delay(1_280_000); // 20 ms
    put(1, supply(&p));
    // the output has to follow
    let mut follows = 0;
    for i in 0..8 {
        output(&p, i % 2 == 1);
        cortex_m::asm::delay(64_000);
        follows += u32::from(high(&p) == (i % 2 == 1));
    }
    output(&p, false);
    put(2, follows);
    let mut eye = Eye::new(&p);
    put(3, eye.temperature() as u32);
    for (place, on) in [(4, false), (6, true)] {
        lamp(&p, on);
        let mut beat = Beat::default();
        let (mut sum, mut ground) = (0i32, 0u32);
        for i in 0..80 {
            let w = eye.window();
            let h = beat.feed(&w);
            if i >= 16 {
                sum += h;
                ground += w.iter().map(|v| u32::from(*v)).sum::<u32>() / 60;
            }
        }
        put(place, (sum / 64) as u32); // 1/64 step
        put(place + 1, ground / 64);
    }
    small_lamp(&p, true);
    put(0, 1);
    loop {
        alive(&p);
    }
}
