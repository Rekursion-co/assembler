//! Program of the rail board R1 for work. Everything runs in one loop: nothing in it waits for more than 0.1 ms, except the sending of an answer, which keeps the rest going.
#![no_std]
#![no_main]

use cortex_m_rt::entry;
use r1_chip::store::{self, Kept};
use r1_chip::{
    Converter, Peripherals, Registers, Serial, alive, clock, clocks, converter_12v, currents, lamps, pins, shunts,
    stand, timers, watchdog,
};
use r1_core::analog::Trim;
use r1_core::board::Board;
use r1_core::bus::{Bus, LONGEST, Then};
use r1_core::setup::{Setup, WORDS};
use r1_core::{ANALOG, CURRENTS};

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    // the watchdog starts the chip again after 0.2 s, and its reset lets the pull-up switch all outputs off
    loop {
        cortex_m::asm::nop();
    }
}

#[entry]
fn main() -> ! {
    let p = unsafe { Peripherals::steal() };
    let mut core = cortex_m::Peripherals::take().unwrap();
    stand::clear();
    clocks(&p);
    pins(&p);
    timers(&p);
    let kept = store::read();
    let mut board = Board::new(kept.as_ref().map_or(Setup::EMPTY, store::setup));
    if let Some(k) = &kept {
        board.trim_in = k.trim_in;
        board.trim_out = k.trim_out;
    }
    let mut registers = Registers::new(&p);
    registers.exchange(&p, 0);
    registers.enable(&p); // all zero in them now: every output is off
    let mut converter = Converter::new(&p);
    let mut serial = Serial::new(&p);
    let mut bus = Bus::new();
    let mut answer = [0u8; LONGEST];
    let (mut now, mut heard, mut on_since) = (0u32, 0u32, None);
    watchdog(&p, 200);
    clock(&mut core);
    stand::put(stand::READY, 1); // the test stand loads this program last and wants to know that it runs

    let mut each_ms = |converter: &mut Converter, board: &mut Board, now: &mut u32, heard: u32| {
        converter.work(&p);
        if !core.SYST.has_wrapped() {
            return;
        }
        *now = now.wrapping_add(1);
        let drive = board.drive(*now);
        let inputs = registers.exchange(&p, drive.bridges);
        let s = converter.sample(inputs);
        if converter.rounds > 0 {
            board.tick(*now, &s);
        }
        currents(&p, &drive.currents, s.supply);
        shunts(&p, drive.shunts);
        // the 12 V converter starts 100 ms after its feed has come, so that the rush of all boards does not add up with the feed itself
        if s.feeds[1] < 17_000 {
            on_since = None;
        } else if on_since.is_none() {
            on_since = Some(*now);
        }
        converter_12v(&p, on_since.is_some_and(|t: u32| now.wrapping_sub(t) > 100));
        lamps(&p, *now % 1000 < 100 || now.wrapping_sub(heard) < 1000, now.wrapping_sub(heard) < 20);
        alive(&p);
    };

    loop {
        each_ms(&mut converter, &mut board, &mut now, heard);
        if !serial.work(&p) {
            continue;
        }
        let then = bus.frame(now, &mut board, &serial.got[..serial.n], &mut answer);
        serial.clear();
        let (n, keep) = match then {
            Then::Nothing => continue,
            Then::Answer(n) => (n, false),
            Then::Keep(n) => (n, true),
        };
        heard = now;
        serial.send(&p, &answer[..n], false, || each_ms(&mut converter, &mut board, &mut now, heard));
        if keep {
            let mut k = kept_or_new(store::read());
            k.setup = *bus.words();
            alive(&p);
            // a new board has no outputs in use. One that is set up anew gets a reset, which switches them off
            store::write(&p, &k);
            cortex_m::peripheral::SCB::sys_reset();
        }
    }
}

fn kept_or_new(k: Option<Kept>) -> Kept {
    k.unwrap_or(Kept { setup: [0; WORDS], trim_in: [Trim::NONE; ANALOG], trim_out: [Trim::NONE; CURRENTS] })
}
