//! Program for the test stand. Resistors take the place of the motors, see load_card.csv. It switches every transistor, measures what follows,
//! leaves the results in the memory and says "ready". It takes less than a second. At the end the braking resistor stays on, so that the stand can see it.
//!
//! The four legs of a motor meet in a star of four resistors of 100 ohm. From A+ also 2.2 ohm and 10 uF lead to 0 V: the rush into this capacitor is larger
//! than the fast switch-off lets pass, so it has to fire again and again until the capacitor is almost full.
#![no_std]
#![no_main]

use cortex_m_rt::entry;
use d4_chip::{
    Encoders, Peripherals, Spi, Wires, alive, brakes, bridges, clamp, clocks, converters, drivers, encoder_pins,
    hand_over, interrupt, lamp, legs, measure, network, pins, serial, stand, watchdog,
};
use step_drive::board::{AXES, Inputs};
use step_drive::lan9252::Chip;
use step_drive::memory::Memory;
use step_drive::sense::{Raw, Sensor};

const STAR: f32 = 100.0;
/// Where the stand finds the results.
mod place {
    pub const BUS: usize = 1;
    pub const AUX: usize = 2;
    pub const HOT: usize = 3; // two
    pub const REST_LEAST: usize = 5;
    pub const REST_MOST: usize = 6;
    pub const UPPERS: usize = 7;
    pub const LOWERS: usize = 8;
    pub const GAIN_LEAST: usize = 9;
    pub const GAIN_MOST: usize = 10;
    pub const TRIPS_UP_LEAST: usize = 11;
    pub const TRIPS_UP_MOST: usize = 12;
    pub const TRIPS_DOWN_LEAST: usize = 13;
    pub const TRIPS_DOWN_MOST: usize = 14;
    pub const BRAKES: usize = 15;
    pub const BRAKE_AMPS: usize = 16;
    pub const ENCODERS: usize = 17;
    pub const CHIP: usize = 18;
    pub const MEMORY: usize = 19;
    pub const NETWORK: usize = 20;
    pub const AMPS: usize = 21; // eight
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        cortex_m::asm::nop();
    }
}

#[interrupt]
fn TIM1_UP_TIM16() {
    hand_over(&unsafe { Peripherals::steal() });
}

struct Stand {
    p: Peripherals,
    encoders: Encoders,
    sensor: Sensor,
}

impl Stand {
    /// Waits for the next numbers of the converters.
    fn next(&mut self) -> Raw {
        while self.p.DMA1.isr().read().bits() & 2 == 0 {}
        alive(&self.p);
        let count = self.encoders.read(&self.p);
        measure(&self.p, count)
    }

    /// Mean of 16 periods after `wait` periods.
    fn look(&mut self, wait: u32, learn: bool) -> Inputs {
        for _ in 0..wait {
            let raw = self.next();
            if learn {
                self.sensor.inputs(&raw, [true; AXES]);
            }
        }
        let mut sum = Inputs::default();
        for _ in 0..16 {
            let raw = self.next();
            let i = self.sensor.inputs(&raw, [false; AXES]);
            let add = |a: &mut f32, b: f32| *a += b / 16.0;
            for k in 0..AXES {
                add(&mut sum.amp[k][0], i.amp[k][0]);
                add(&mut sum.amp[k][1], i.amp[k][1]);
                add(&mut sum.home[k], i.home[k]);
            }
            add(&mut sum.bus, i.bus);
            add(&mut sum.aux, i.aux);
            add(&mut sum.brakes, i.brakes);
            add(&mut sum.hot[0], i.hot[0]);
            add(&mut sum.hot[1], i.hot[1]);
        }
        sum
    }

    /// Puts the legs of motor k high (true) or low, A+ A- B+ B-. Counts how often the fast switch-off fires until the capacitor at A+ has settled.
    fn legs(&mut self, k: usize, high: [bool; 4]) -> u32 {
        let mut all = [[0.0; 4]; AXES];
        all[k] = high.map(|h| if h { 1.0 } else { 0.0 });
        legs(&all);
        let (mut trips, mut quiet) = (0, 0);
        while quiet < 5 && trips < 200 {
            if self.next().trip[k] {
                trips += 1;
                quiet = 0;
                drivers(&self.p, k, true);
            } else {
                quiet += 1;
            }
        }
        trips
    }
}

fn put(at: usize, v: f32) {
    stand::put(at, v.to_bits());
}

fn near(v: f32, want: f32, part: f32) -> bool {
    v > want * (1.0 - part) && v < want * (1.0 + part)
}

/// Encoder inputs that have to be high for a set of open brakes. The + line of input n follows the node of brake `a`, the - line that of brake `b`.
/// The node stands at 24 V while its brake is shut. The input is high when + is up and - is not.
fn expected(open: usize) -> u8 {
    const WIRES: [(usize, usize); 8] = [(0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3), (2, 0), (3, 1)];
    let up = |k: usize| open >> k & 1 == 0;
    WIRES.iter().enumerate().fold(0, |m, (n, (a, b))| m | ((up(*a) && !up(*b)) as u8) << n)
}

#[entry]
fn main() -> ! {
    let p = unsafe { Peripherals::steal() };
    let mut core = cortex_m::Peripherals::take().unwrap();
    stand::clear();
    clocks(&p);
    pins();

    // memory of the network chip, then the chip itself
    let memory = Memory { wire: Wires }.set(serial());
    stand::put(place::MEMORY, memory.is_ok() as u32);
    network(true);
    let mut chip = Chip::new(Spi::new(&p));
    let mut ready = false;
    for _ in 0..300 {
        cortex_m::asm::delay(d4_chip::CLOCK / 1000);
        ready = chip.ready();
        if ready {
            break;
        }
    }
    stand::put(place::CHIP, chip.get(0x050) >> 16);
    // it has read its memory without a fault, and knows that a processor sits beside it
    let good = ready && chip.read(0x0110, 1).is_ok_and(|v| v & 1 != 0) && chip.read(0x0140, 1) == Ok(0x80);
    stand::put(place::NETWORK, good as u32);

    bridges(&p, &mut core);
    let encoders = Encoders::new(&p);
    converters(&p, &mut core);
    cortex_m::peripheral::NVIC::mask(d4_chip::Interrupt::DMA1_CH1); // here the loop waits for the numbers itself
    watchdog(&p);
    let mut t = Stand { p, encoders, sensor: Sensor::new() };

    // all off: rest of the amplifiers, supplies, temperatures
    let i = t.look(2000, true);
    let rests = t.sensor.rest.as_flattened();
    put(place::REST_LEAST, rests.iter().copied().fold(f32::MAX, f32::min));
    put(place::REST_MOST, rests.iter().copied().fold(0.0, f32::max));
    put(place::BUS, i.bus);
    put(place::AUX, i.aux);
    put(place::HOT, i.hot[0]);
    put(place::HOT + 1, i.hot[1]);

    let (mut uppers, mut lowers) = (0u32, 0u32);
    let (mut gain, mut up, mut down) = ((f32::MAX, 0.0f32), (u32::MAX, 0u32), (u32::MAX, 0u32));
    for k in 0..AXES {
        drivers(&t.p, k, true);
        t.legs(k, [false; 4]);
        // one leg high: a quarter of the supply stands at the star, and each low leg carries the same current
        let mut seen = [[0.0f32; 2]; 4];
        for (leg, s) in seen.iter_mut().enumerate() {
            let trips = t.legs(k, core::array::from_fn(|n| n == leg));
            if leg == 0 {
                up = (up.0.min(trips), up.1.max(trips));
            }
            let i = t.look(0, false);
            *s = i.amp[k].map(|a| -a * STAR / (0.25 * i.bus)); // the current comes in through a low leg. 1 is right
            let trips = t.legs(k, [false; 4]);
            if leg == 0 {
                down = (down.0.min(trips), down.1.max(trips));
            }
        }
        let good = |v: f32| near(v, 1.0, 0.15);
        // seen[leg][0] is the current in A+, [1] that in B+
        let high = [good(seen[0][1]), good(seen[1][0]), good(seen[2][0]), good(seen[3][0])];
        // a lower transistor that stays off sends its share through the others: 1.33 instead of 1
        let low = [
            good(seen[1][0]),
            good(seen[2][0]) && good(seen[3][1]),
            good(seen[0][1]),
            good(seen[0][1]) && good(seen[1][1]),
        ];
        for n in 0..4 {
            uppers |= (high[n] as u32) << (4 * k + n);
            lowers |= (low[n] as u32) << (4 * k + n);
        }
        // three legs high, one low: three times the current, for the size of the shunts and the gain
        for (w, leg) in [0, 2].into_iter().enumerate() {
            t.legs(k, core::array::from_fn(|n| n != leg));
            let i = t.look(0, false);
            let g = -i.amp[k][w] * STAR / (0.75 * i.bus);
            put(place::AMPS + 2 * k + w, -i.amp[k][w]);
            gain = (gain.0.min(g), gain.1.max(g));
            t.legs(k, [false; 4]);
        }
        drivers(&t.p, k, false);
    }
    stand::put(place::UPPERS, uppers);
    stand::put(place::LOWERS, lowers);
    put(place::GAIN_LEAST, gain.0);
    put(place::GAIN_MOST, gain.1);
    stand::put(place::TRIPS_UP_LEAST, up.0);
    stand::put(place::TRIPS_UP_MOST, up.1);
    stand::put(place::TRIPS_DOWN_LEAST, down.0);
    stand::put(place::TRIPS_DOWN_MOST, down.1);

    // all sixteen sets of brakes: each home input and each encoder input has to follow
    let (mut homes, mut turns) = (0u32, 0u32);
    for open in 0..16usize {
        brakes(core::array::from_fn(|k| open >> k & 1 != 0));
        let i = t.look(50, false);
        let right = (0..AXES).all(|k| if open >> k & 1 != 0 { i.home[k] < 2.0 } else { i.home[k] > 0.85 * i.aux });
        homes |= (right as u32) << open;
        turns |= ((encoder_pins() == expected(open)) as u32) << open;
        if open == 15 {
            put(place::BRAKE_AMPS, i.brakes * 24.0 / i.aux);
        }
    }
    brakes([false; AXES]);
    stand::put(place::BRAKES, homes);
    stand::put(place::ENCODERS, turns);

    clamp(true);
    lamp(true);
    stand::put(stand::READY, 1);
    loop {
        t.next();
    }
}
