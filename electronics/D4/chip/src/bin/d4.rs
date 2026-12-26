//! Program of the step drive D4 for work. Three things run at once: the interrupt of the converters works out everything for the next period of the bridges,
//! the common clock takes over the targets, and the loop in `main` talks to the network chip.
#![no_std]
#![no_main]

use core::sync::atomic::{AtomicU32, Ordering};

use cortex_m::register::basepri;
use cortex_m_rt::entry;
use d4_chip::{
    Encoders, Peripherals, Spi, WORK, Wires, alive, brakes, bridges, clamp, clock_seen, clocks, common_clock,
    converters, drivers, halves, hand_over, interrupt, lamp, legs, measure, network, pins, serial, stand, watchdog,
};
use step_drive::RATE;
use step_drive::axis::State;
use step_drive::board::{AXES, Board, Identity};
use step_drive::bus::{Bus, Door};
use step_drive::memory::Memory;
use step_drive::sense::Sensor;

/// The project has no vendor ID yet: 0. The control program finds the board by its place on the line.
const WHO: Identity = Identity { vendor: 0, product: 0x4434_0001, revision: 1, serial: 0 };

struct Fast {
    board: Board,
    sensor: Sensor,
    encoders: Option<Encoders>,
    on: [bool; AXES],
    /// Periods since the drivers of a motor went off.
    rests: [u32; AXES],
}

static mut FAST: Fast =
    Fast { board: Board::new(WHO), sensor: Sensor::new(), encoders: None, on: [false; AXES], rests: [0; AXES] };
/// # Safety
/// Only one of the three may hold it at a time: the two interrupts lie on the same level, and the loop shuts them out with `Hold`.
unsafe fn fast() -> &'static mut Fast {
    let place = &raw mut FAST;
    unsafe { &mut *place }
}

/// Periods since the loop in `main` came round.
static LOST: AtomicU32 = AtomicU32::new(0);
/// The longest time that the work of a period has taken, in steps of the clock. 6400 are there.
static LONGEST: AtomicU32 = AtomicU32::new(0);

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    // the watchdog starts the chip again within 5 ms, and its reset lets the resistors switch all drivers and brakes off
    cortex_m::interrupt::disable();
    loop {
        cortex_m::asm::nop();
    }
}

#[interrupt]
fn TIM1_UP_TIM16() {
    hand_over(&unsafe { Peripherals::steal() });
}

#[interrupt]
fn DMA1_CH1() {
    let began = cortex_m::peripheral::DWT::cycle_count();
    let p = unsafe { Peripherals::steal() };
    let f = unsafe { fast() };
    let Some(encoders) = &mut f.encoders else { return };
    let raw = measure(&p, encoders.read(&p));
    let inputs = f.sensor.inputs(&raw, f.rests.map(|t| t > RATE / 1000));
    let out = f.board.fast(inputs);
    for (k, a) in out.axis.iter().enumerate() {
        if a.power.on != f.on[k] {
            f.on[k] = a.power.on;
            drivers(&p, k, a.power.on);
        }
        f.rests[k] = if a.power.on { 0 } else { f.rests[k].saturating_add(1) };
    }
    legs(&out.axis.map(|a| halves(&a.power)));
    brakes(out.axis.map(|a| a.brake));
    clamp(out.clamp);
    // the loop has 100 ms to come round: its longest job is an answer to the control program
    if LOST.fetch_add(1, Ordering::Relaxed) < RATE / 10 {
        alive(&p);
    }
    let took = cortex_m::peripheral::DWT::cycle_count().wrapping_sub(began);
    if took > LONGEST.load(Ordering::Relaxed) {
        LONGEST.store(took, Ordering::Relaxed);
    }
}

#[interrupt]
fn EXTI9_5() {
    clock_seen(&unsafe { Peripherals::steal() });
    unsafe { fast() }.board.sync();
}

/// Holds both interrupts off while the loop reads or writes the board. The interrupt of the bridges goes on.
struct Hold;

impl Door for Hold {
    fn open<R>(&self, f: impl FnOnce(&mut Board) -> R) -> R {
        unsafe { basepri::write(WORK) };
        cortex_m::asm::isb();
        let r = f(unsafe { &mut fast().board });
        unsafe { basepri::write(0) };
        r
    }
}

#[entry]
fn main() -> ! {
    let p = unsafe { Peripherals::steal() };
    let mut core = cortex_m::Peripherals::take().unwrap();
    stand::clear();
    clocks(&p);
    pins();
    core.DCB.enable_trace();
    core.DWT.enable_cycle_counter();
    // the network chip reads its memory when its reset ends. A new board gets the content here
    let memory = Memory { wire: Wires }.set(serial());
    network(true);
    bridges(&p, &mut core);
    // nobody else runs yet
    unsafe {
        let f = fast();
        f.board.identity.serial = serial();
        f.encoders = Some(Encoders::new(&p));
    }
    converters(&p, &mut core);
    common_clock(&p, &mut core);
    watchdog(&p);
    let mut bus = Bus::new(Spi::new(&p));
    stand::put(stand::READY, 1); // the test stand loads this program last and wants to know that it runs
    loop {
        bus.poll(&Hold);
        LOST.store(0, Ordering::Relaxed);
        stand::put(1, LONGEST.load(Ordering::Relaxed));
        // red lamp: steady for a fault of a motor, fast for a dead memory, slow for trouble on the network
        let (ticks, fault) = Hold.open(|b| (b.age(), b.axis.iter().any(|a| a.state == State::Fault)));
        lamp(fault || memory.is_err() && ticks / 2500 % 2 == 0 || bus.error && ticks / 12_500 % 2 == 0);
    }
}
