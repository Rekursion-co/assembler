//! The parts of C1 that the program for the probe of the gauge cell uses in another way. Never run on a chip.
//!
//! | Pin | What |
//! |---|---|
//! | PA5, PA6, PA7, PA4, PB2 | converter ADS1220 of the four pairs of gauges |
//! | PA2 | data of the shake sensor, terminal 4 of the nest: open drain, C1 pulls it up to 3.3 V |
//! | PC6 | clock of the shake sensor, terminal A of the scale. R49 has to be off, or it rests at 5 V |
//! | PB0 | pulses of the wrist sensor, terminal Z of the scale: timer 3 |

use gauge_core::shake::{ADDRESS, LONGEST, Talk};
use gauge_core::{Card, Constants};

use super::{CLOCK, Converters, Peripherals, store, two};

const US: u32 = CLOCK / 1_000_000;

/// After [`super::clocks`] and [`super::pins`].
pub fn pins(p: &Peripherals) {
    // both wires rest high before they become outputs
    p.GPIOA.bsrr().write(|w| w.bs2().set_bit());
    p.GPIOC.bsrr().write(|w| w.bs6().set_bit());
    p.GPIOA.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(2, 1)])) });
    p.GPIOC.moder().modify(|r, w| unsafe { w.bits(two(r.bits(), &[(6, 1)])) });
    // timer 1 counts microseconds
    p.TIM1.psc().write(|w| unsafe { w.bits(US - 1) });
    p.TIM1.arr().write(|w| unsafe { w.bits(0xFFFF) });
    p.TIM1.egr().write(|w| w.ug().set_bit());
    p.TIM1.cr1().modify(|_, w| w.cen().set_bit());
}

fn micros(p: &Peripherals) -> u16 {
    p.TIM1.cnt().read().bits() as u16
}

/// The converter of the four pairs. [`gauge_core::probe::Probe::ask`] says what comes next.
pub struct Pairs {
    since: u16,
    /// us before the conversion starts. None: it runs
    rest: Option<u16>,
    again: u32,
}

impl Pairs {
    pub fn new(p: &Peripherals, card: &Card) -> Pairs {
        Converters::speak(p);
        let mut b = Pairs { since: 0, rest: None, again: 0 };
        b.set_up(p, card);
        b
    }

    fn set_up(&mut self, p: &Peripherals, card: &Card) {
        Converters::talk(p, 0, &mut [0x06]); // reset, then 50 us of rest
        cortex_m::asm::delay(60 * US);
        Converters::talk(p, 0, &mut [0x48, 0x40]); // register 2: reference at REFP0 and REFN0
        self.choose(p, card);
    }

    fn choose(&mut self, p: &Peripherals, card: &Card) {
        let a = card.probe.ask();
        Converters::talk(p, 0, &mut [0x41, a.registers[0], a.registers[1]]);
        (self.since, self.rest) = (micros(p), Some(a.rest));
    }

    /// Call it often.
    pub fn work(&mut self, p: &Peripherals, card: &mut Card, now: u32) {
        if let Some(rest) = self.rest {
            if micros(p).wrapping_sub(self.since) >= rest {
                Converters::talk(p, 0, &mut [0x08]);
                self.rest = None;
            }
        } else if p.GPIOB.idr().read().bits() >> 2 & 1 == 0 {
            let mut d = [0; 3];
            Converters::talk(p, 0, &mut d);
            card.converted(now, i32::from_be_bytes([d[0], d[1], d[2], 0]) >> 8);
            self.choose(p, card);
        } else if card.probe.silent(now) && now.wrapping_sub(self.again) > 500 {
            self.again = now;
            self.set_up(p, card);
        }
    }
}

/// The two wires of the shake sensor, one bit in each call: 7 us. The unit of the chip for this has no pin at a terminal.
pub struct Wires {
    talk: Option<Talk>,
    byte: usize,
    bit: u8,
    shift: u8,
    got: [u8; LONGEST],
    free: u8,
}

impl Default for Wires {
    fn default() -> Self {
        Wires { talk: None, byte: 0, bit: 0, shift: 0, got: [0; LONGEST], free: 0 }
    }
}

fn data(p: &Peripherals, high: bool) {
    p.GPIOA.bsrr().write(|w| if high { w.bs2().set_bit() } else { w.br2().set_bit() });
}

fn clock(p: &Peripherals, high: bool) {
    p.GPIOC.bsrr().write(|w| if high { w.bs6().set_bit() } else { w.br6().set_bit() });
}

fn seen(p: &Peripherals) -> bool {
    p.GPIOA.idr().read().bits() >> 2 & 1 == 1
}

/// Starts and ends with the clock low. The pull-up of 5 kOhm needs about 1 us to lift the cable.
fn one_bit(p: &Peripherals, out: bool) -> bool {
    data(p, out);
    cortex_m::asm::delay(4 * US);
    clock(p, true);
    cortex_m::asm::delay(5 * US / 2);
    let b = seen(p);
    clock(p, false);
    cortex_m::asm::delay(US / 2);
    b
}

impl Wires {
    /// Data falls while the clock is high.
    fn start(p: &Peripherals) {
        data(p, true);
        cortex_m::asm::delay(3 * US);
        clock(p, true);
        cortex_m::asm::delay(2 * US);
        data(p, false);
        cortex_m::asm::delay(US);
        clock(p, false);
    }

    /// Data rises while the clock is high.
    fn stop(p: &Peripherals) {
        data(p, false);
        cortex_m::asm::delay(2 * US);
        clock(p, true);
        cortex_m::asm::delay(US);
        data(p, true);
    }

    fn end(&mut self, p: &Peripherals, card: &mut Card, now: u32, heard: Option<usize>) {
        Wires::stop(p);
        self.talk = None;
        card.shake.answer(now, heard.map(|n| &self.got[..n]));
    }

    /// Call it often.
    pub fn work(&mut self, p: &Peripherals, card: &mut Card, now: u32) {
        let Some(talk) = self.talk else {
            self.talk = card.shake.next(now);
            (self.byte, self.bit, self.free) = (0, 0, 0);
            return;
        };
        let (register, value, many) = match talk {
            Talk::Write(r, v) => (r, v, 0),
            Talk::Read(r, n) => (r, ADDRESS << 1 | 1, n),
        };
        if self.bit == 0 && self.byte == 0 && !seen(p) {
            // the sensor still sends a byte from before our last start: clock it out
            if self.free == 20 {
                self.end(p, card, now, None);
                return;
            }
            self.free += 1;
            clock(p, false);
            cortex_m::asm::delay(4 * US);
            clock(p, true);
            cortex_m::asm::delay(2 * US);
            return;
        }
        if self.bit == 0 && (self.byte == 0 || self.byte == 2 && many > 0) {
            Wires::start(p);
        }
        let ours = self.byte < 3;
        if self.bit < 8 {
            let out = match self.byte {
                0 => ADDRESS << 1,
                1 => register,
                2 => value,
                _ => 0xFF, // the sensor drives the wire
            };
            let b = one_bit(p, out >> (7 - self.bit) & 1 == 1);
            self.shift = self.shift << 1 | u8::from(b);
            self.bit += 1;
            return;
        }
        // ninth bit: who has listened pulls the wire down, and we do not after the last byte
        let last = self.byte == 2 + many;
        let refused = one_bit(p, ours || last);
        if ours && refused {
            self.end(p, card, now, None);
            return;
        }
        if !ours {
            self.got[self.byte - 3] = self.shift;
        }
        (self.bit, self.byte) = (0, self.byte + 1);
        if last {
            self.end(p, card, now, Some(many));
        }
    }
}

/// The pulses of the wrist sensor: timer 3 keeps the time of the last rise and of the last fall.
pub struct Pulses {
    rise: u16,
    known: bool,
}

impl Pulses {
    pub fn new(p: &Peripherals) -> Pulses {
        let t = &p.TIM3;
        t.psc().write(|w| unsafe { w.bits(3) }); // 16 MHz, so half of the round of 16 bits is longer than a pulse
        t.arr().write(|w| unsafe { w.bits(0xFFFF) });
        t.egr().write(|w| w.ug().set_bit());
        // both channels listen to the pin of channel 3, with a filter of 8 clocks
        t.ccmr2_input().write(|w| unsafe { w.bits(1 | 3 << 4 | 2 << 8 | 3 << 12) });
        t.ccer().write(|w| unsafe { w.bits(1 << 8 | 1 << 12 | 1 << 13) }); // channel 4: falling
        t.cr1().modify(|_, w| w.cen().set_bit());
        Pulses { rise: 0, known: false }
    }

    /// Call it at least every 0.9 ms.
    pub fn work(&mut self, p: &Peripherals, card: &mut Card, now: u32) {
        let t = &p.TIM3;
        let flags = t.sr().read().bits();
        if flags & 1 << 3 == 0 {
            return;
        }
        let rise = t.ccr3().read().bits() as u16; // reading clears the flag
        let fall = t.ccr4().read().bits() as u16;
        let period = rise.wrapping_sub(self.rise);
        // with a small angle the next fall is already there. It belongs to the new pulse
        let high = fall.wrapping_sub(if (rise.wrapping_sub(fall) as i16) >= 0 { self.rise } else { rise });
        let whole = self.known && flags & 1 << 11 == 0; // bit 11: a rise was missed
        if !whole {
            t.sr().write(|w| unsafe { w.bits(0xFFFF & !(1 << 11)) }); // a one changes nothing, so no new edge gets lost
        }
        (self.rise, self.known) = (rise, true);
        if whole {
            card.wrist.pulse(now, 2 * u32::from(period), 2 * u32::from(high));
        }
    }
}

/// "GAUG"
const KEPT: u32 = 0x4741_5547;
const LEN: usize = 18;

pub fn read() -> Option<Constants> {
    let w = store::numbers::<LEN>(KEPT)?;
    let v = w.map(|x| x as i32);
    Some(Constants {
        slope: core::array::from_fn(|a| core::array::from_fn(|k| v[3 * a + k])),
        cubic: [v[9], v[10], v[11]],
        zero: [v[12], v[13], v[14]],
        floor: w[15] as u16,
        address: w[16] as u16,
        known: true,
    })
}

/// Takes about 25 ms, and the processor stands still meanwhile.
pub fn write(p: &Peripherals, c: &Constants) {
    let mut w = [0u32; LEN];
    let v = c.slope.iter().flatten().chain(&c.cubic).chain(&c.zero);
    w.iter_mut().zip(v).for_each(|(w, v)| *w = *v as u32);
    (w[15], w[16]) = (c.floor.into(), c.address.into());
    store::keep(p, KEPT, w);
}
