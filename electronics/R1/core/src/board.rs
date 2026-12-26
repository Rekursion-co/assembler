//! The state of the board: what the inputs show, which outputs are on and for how long.

use crate::analog::{self, Trim};
use crate::setup::{In, Out, Setup};
use crate::{ANALOG, BRIDGES, CHANNELS, CURRENTS, MODULES};

/// A motor that turns around first stands still for this time.
pub const REST_MS: u32 = 100;
/// An input has to show the same for so many readings of 1 ms.
pub const STEADY: u8 = 4;
/// After an overload the shunt of an input stays open for this time.
const OPEN_MS: u32 = 1000;

/// What the chip reads every millisecond.
#[derive(Clone, Copy, Debug)]
pub struct Sample {
    /// Bit 0 is DI1.
    pub inputs: u32,
    /// Sums of the converter, AI1 first.
    pub analog: [u32; ANALOG],
    pub vacuum: u32,
    /// Supply of the converter in mV.
    pub supply: u32,
    /// Feeds in mV: the one that stays on, the one that a stop cuts, and 12 V.
    pub feeds: [u32; 3],
}

impl Sample {
    pub const NONE: Sample = Sample { inputs: 0, analog: [0; ANALOG], vacuum: 0, supply: 3300, feeds: [0; 3] };
}

/// What the chip puts on its pins.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Drive {
    /// Two bits for each bridge: IN1 (A plus) and IN2 (B plus). S1 first.
    pub bridges: u16,
    /// uA for each current output.
    pub currents: [u16; CURRENTS],
    /// Shunts that are connected, bit 0 is AI1.
    pub shunts: u16,
}

#[derive(Clone, Copy, Debug)]
struct Bridge {
    was: u8,
    since: u32,
}

#[derive(Clone, Copy, Debug)]
pub struct State {
    /// Outputs that are on, as the control program sees them.
    pub coils: u8,
    /// End of the time for outputs that were switched on for a while.
    pub until: [Option<u32>; CHANNELS],
    /// Kind of each analog input: 0 is 0 to 5 V in mV, 1 is 1 to 5 V, 2 is 0 to 20 mA in uA, 3 is 4 to 20 mA.
    pub range: [u16; CHANNELS],
    /// Asked currents in uA.
    pub currents: [u16; CHANNELS],
    /// Last call to this module.
    pub heard: u32,
    pub watched: u8,
}

pub struct Board {
    pub setup: Setup,
    pub state: [State; MODULES],
    pub trim_in: [Trim; ANALOG],
    pub trim_out: [Trim; CURRENTS],
    pub silence_ms: u32,
    /// How often dangerous outputs were switched off because nobody called.
    pub silences: u16,
    pub feeds: [u32; 3],
    inputs: u32,
    steady: [u8; 32],
    mv: [u32; ANALOG],
    vacuum: u32,
    open_until: [Option<u32>; ANALOG],
    bridges: [Bridge; BRIDGES],
}

/// True if `now` has reached `t`, also when the counter of milliseconds starts again from zero after 49 days.
fn reached(now: u32, t: u32) -> bool {
    now.wrapping_sub(t) < u32::MAX / 2
}

impl Board {
    pub const fn new(setup: Setup) -> Board {
        const STATE: State = State {
            coils: 0,
            until: [None; CHANNELS],
            range: [0; CHANNELS],
            currents: [0; CHANNELS],
            heard: 0,
            watched: 0,
        };
        let mut state = [STATE; MODULES];
        let mut i = 0;
        while i < MODULES {
            if let Some(m) = setup.modules[i] {
                state[i].watched = m.watched;
            }
            i += 1;
        }
        Board {
            silence_ms: setup.silence_ms,
            setup,
            state,
            trim_in: [Trim::NONE; ANALOG],
            trim_out: [Trim::NONE; CURRENTS],
            silences: 0,
            feeds: [0; 3],
            inputs: 0,
            steady: [0; 32],
            mv: [0; ANALOG],
            vacuum: 0,
            open_until: [None; ANALOG],
            bridges: [Bridge { was: 0, since: 0 }; BRIDGES],
        }
    }

    /// Takes in new readings and lets time pass. Call it every millisecond.
    pub fn tick(&mut self, now: u32, s: &Sample) {
        self.feeds = s.feeds;
        for (i, n) in self.steady.iter_mut().enumerate() {
            let new = s.inputs >> i & 1;
            if new == self.inputs >> i & 1 {
                *n = 0;
            } else {
                *n += 1;
                if *n >= STEADY {
                    self.inputs ^= 1 << i;
                    *n = 0;
                }
            }
        }
        for (i, mv) in self.mv.iter_mut().enumerate() {
            let v = analog::millivolts(s.analog[i], s.supply);
            *mv = (*mv * 7 + v * 16) / 8; // running mean over about eight readings, in sixteenths of a mV
        }
        self.vacuum = (self.vacuum * 7 + analog::millivolts(s.vacuum, s.supply) * 16) / 8;
        let shunts = self.wanted_shunts();
        for i in 0..ANALOG {
            if self.open_until[i].is_some_and(|t| reached(now, t)) {
                self.open_until[i] = None;
            }
            // not the mean here: a pin with 24 V on it has to be let go at once
            if shunts >> i & 1 == 1
                && self.open_until[i].is_none()
                && analog::microamps(analog::millivolts(s.analog[i], s.supply)) > analog::TOO_MUCH
            {
                self.open_until[i] = Some(now.wrapping_add(OPEN_MS));
            }
        }
        for (m, st) in self.setup.modules.iter().zip(&mut self.state) {
            let Some(m) = m else { continue };
            for c in 0..CHANNELS {
                if st.until[c].is_some_and(|t| reached(now, t)) {
                    st.until[c] = None;
                    st.coils &= !(1 << c);
                }
            }
            if m.kind.switches() && st.coils & st.watched != 0 && now.wrapping_sub(st.heard) >= self.silence_ms {
                for c in 0..CHANNELS {
                    if st.watched >> c & 1 == 1 {
                        st.until[c] = None;
                    }
                }
                st.coils &= !st.watched;
                self.silences = self.silences.saturating_add(1);
            }
        }
    }

    fn wanted_shunts(&self) -> u16 {
        let mut out = 0;
        for (m, st) in self.setup.modules.iter().zip(&self.state) {
            let Some(m) = m else { continue };
            for c in 0..CHANNELS {
                if let In::Analog(i) = m.inputs[c] {
                    if st.range[c] >= 2 {
                        out |= 1 << i;
                    }
                }
            }
        }
        out
    }

    /// State of an old input channel.
    pub fn input(&self, module: usize, c: usize) -> bool {
        match self.setup.modules[module].map(|m| m.inputs[c]) {
            Some(In::Digital(i)) => self.inputs >> i & 1 == 1,
            _ => false,
        }
    }

    /// Number that an old analog channel gives: mV or uA.
    pub fn value(&self, module: usize, c: usize) -> u16 {
        let Some(m) = self.setup.modules[module] else { return 0 };
        let v = match m.inputs[c] {
            In::Analog(i) => {
                let i = usize::from(i);
                let mv = self.trim_in[i].apply((self.mv[i] + 8) / 16);
                match self.state[module].range[c] {
                    2 | 3 if self.open_until[i].is_some() => analog::TOO_MUCH,
                    2 | 3 => analog::microamps(mv),
                    _ => mv,
                }
            }
            In::Vacuum => analog::like_vacuum_head((self.vacuum + 8) / 16),
            _ => 0,
        };
        v.min(65535) as u16
    }

    /// What the pins have to do now.
    pub fn drive(&mut self, now: u32) -> Drive {
        let (mut halves, mut ahead, mut back) = (0u16, 0u8, 0u8);
        let mut currents = [0u16; CURRENTS];
        for (m, st) in self.setup.modules.iter().zip(&self.state) {
            let Some(m) = m else { continue };
            for c in 0..CHANNELS {
                let on = st.coils >> c & 1 == 1;
                match m.outputs[c] {
                    Out::Half(h) if on => halves |= 1 << h,
                    Out::Ahead(b) if on => ahead |= 1 << b,
                    Out::Back(b) if on => back |= 1 << b,
                    Out::Current(o) => {
                        currents[usize::from(o)] =
                            self.trim_out[usize::from(o)].apply(u32::from(st.currents[c])).min(20_000) as u16
                    }
                    _ => {}
                }
            }
        }
        let mut bridges = 0u16;
        for (b, bridge) in self.bridges.iter_mut().enumerate() {
            // IN1 high lifts A, IN2 high lifts B. Both high pull both sides to 0 V, both low let go
            let want = match (ahead >> b & 1, back >> b & 1, halves >> (2 * b) & 3) {
                (1, 1, _) => 0, // up and down at once: neither
                (1, 0, _) => 1,
                (0, 1, _) => 2,
                (_, _, 1) => 2, // A pulls to 0 V, B goes to plus, where the other end of its own load is
                (_, _, 2) => 1,
                (_, _, 3) => 3,
                _ => 0,
            };
            let motor = (ahead | back) >> b & 1 == 1;
            if motor && want != 0 && bridge.was != 0 && want != bridge.was && now.wrapping_sub(bridge.since) < REST_MS {
                continue; // turns around: first let go
            }
            if want != 0 {
                bridge.was = want;
                bridge.since = now;
            }
            bridges |= u16::from(want) << (2 * b);
        }
        let mut shunts = self.wanted_shunts();
        for (i, t) in self.open_until.iter().enumerate() {
            if t.is_some() {
                shunts &= !(1 << i);
            }
        }
        Drive { bridges, currents, shunts }
    }
}
