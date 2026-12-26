//! Program for the test stand: supply, thermometer, image chip in the dark and with the lamp. The optics are not there yet, so the lamp only shines
//! at the chip from the side. It takes about 0.2 s. The outputs are measured later by N22, because the test field has no pad for them.
#![no_std]
#![no_main]

use g031::{Peripherals, alive, put, supply, watchdog};
use t1_chip::{Eye, begin, show, small_lamp};
use t1_core::{Camera, PIXELS};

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
    watchdog(&p, 1500);
    cortex_m::asm::delay(3_200_000); // 50 ms for all supplies
    put(1, supply(&p));
    let mut picture = [0i16; PIXELS];
    let mut eye = Eye::new(&p, &mut picture);
    put(2, eye.temperature() as u32);
    // the zero of the chip, 0.3 to 0.9 V by its data sheet
    put(3, u32::from(eye.zero));
    let mean = |v: &[i16; PIXELS]| v.iter().map(|x| i32::from(*x)).sum::<i32>() / PIXELS as i32;
    // longest exposure: the lamp has to be seen, and no pixel may stay dark or be stuck
    eye.shoot(8000, &mut picture);
    put(4, mean(&picture) as u32);
    put(5, picture.iter().map(|v| i32::from(*v)).min().unwrap_or(0) as u32);
    // the converter for the output follows: 1.5 V, measured at the pads of the nest later
    show(&p, 32768);
    small_lamp(&p, true);
    put(0, 1);
    loop {
        alive(&p);
    }
}
