//! Which old module and channel sits on which pin of this board. `../plan.py` writes the words into `setup.csv`, the test stand or `../setup.py` puts them into the chip.
//!
//! | Word | What |
//! |---|---|
//! | 0 | 0x5231 |
//! | 1 | time without a call until dangerous outputs go off, in 0.1 s, in the high byte. Number of modules in the low byte |
//! | then for each module | kind in the high byte (1 DIO8, 2 RL8, 3 AI8, 4 AO8), address in the low byte |
//! | | eight words, one for each channel: output in the high byte, input in the low byte |
//! | | outputs that go off when the line is silent, one bit each |

use crate::{ANALOG, BRIDGES, CHANNELS, CURRENTS, INPUTS, MODULES};

pub const MARK: u16 = 0x5231;
/// Most words of a setup.
pub const WORDS: usize = 2 + 10 * MODULES;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Dio8,
    Rl8,
    Ai8,
    Ao8,
}

impl Kind {
    pub fn switches(self) -> bool {
        matches!(self, Kind::Dio8 | Kind::Rl8)
    }
}

/// What an old input channel reads.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum In {
    None,
    /// 0 is DI1
    Digital(u8),
    /// 0 is AI1
    Analog(u8),
    Vacuum,
}

/// What an old output channel works.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Out {
    None,
    /// One half of a bridge pulls to 0 V. 0 is S1A, 1 S1B, 8 L1A
    Half(u8),
    /// A whole bridge: A plus and B minus
    Ahead(u8),
    /// A minus and B plus
    Back(u8),
    /// 0 is AO1
    Current(u8),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Module {
    pub kind: Kind,
    pub address: u8,
    pub inputs: [In; CHANNELS],
    pub outputs: [Out; CHANNELS],
    /// Outputs that go off when the line is silent.
    pub watched: u8,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Setup {
    pub silence_ms: u32,
    pub modules: [Option<Module>; MODULES],
}

/// Why words are refused.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Wrong {
    Mark,
    Length,
    Time,
    Kind,
    Address,
    Pin,
    /// Two channels want the same output in ways that do not go together.
    Twice,
}

impl Setup {
    pub const EMPTY: Setup = Setup { silence_ms: 3000, modules: [None; MODULES] };

    pub fn from_words(w: &[u16]) -> Result<Setup, Wrong> {
        if w.first() != Some(&MARK) || w.len() < 2 {
            return Err(Wrong::Mark);
        }
        let n = usize::from(w[1] & 0xFF);
        if n > MODULES || w.len() < 2 + 10 * n {
            return Err(Wrong::Length);
        }
        let silence_ms = u32::from(w[1] >> 8) * 100;
        if silence_ms < 500 {
            return Err(Wrong::Time);
        }
        let mut s = Setup { silence_ms, modules: [None; MODULES] };
        let mut halves = 0u16;
        let mut ahead = 0u8;
        let mut back = 0u8;
        let mut currents = 0u8;
        for m in 0..n {
            let w = &w[2 + 10 * m..12 + 10 * m];
            let kind = match w[0] >> 8 {
                1 => Kind::Dio8,
                2 => Kind::Rl8,
                3 => Kind::Ai8,
                4 => Kind::Ao8,
                _ => return Err(Wrong::Kind),
            };
            let address = (w[0] & 0xFF) as u8;
            if !(1..=246).contains(&address) || s.modules.iter().flatten().any(|o| o.address == address) {
                return Err(Wrong::Address);
            }
            let mut module = Module {
                kind,
                address,
                inputs: [In::None; CHANNELS],
                outputs: [Out::None; CHANNELS],
                watched: (w[9] & 0xFF) as u8,
            };
            for c in 0..CHANNELS {
                let (o, i) = ((w[1 + c] >> 8) as u8, (w[1 + c] & 0xFF) as u8);
                module.inputs[c] = match (i, kind) {
                    (0, _) => In::None,
                    (0x40, Kind::Ai8) => In::Vacuum,
                    (i, Kind::Ai8) if usize::from(i) <= ANALOG => In::Analog(i - 1),
                    (i, Kind::Dio8 | Kind::Rl8) if usize::from(i) <= INPUTS => In::Digital(i - 1),
                    _ => return Err(Wrong::Pin),
                };
                let x = o & 0x0F;
                let once = |seen: bool| if seen { Err(Wrong::Twice) } else { Ok(()) };
                module.outputs[c] = match (o >> 4, kind) {
                    (0, _) if o == 0 => Out::None,
                    (1, Kind::Dio8 | Kind::Rl8) => {
                        once(halves >> x & 1 == 1 || (ahead | back) >> (x / 2) & 1 == 1)?;
                        halves |= 1 << x;
                        Out::Half(x)
                    }
                    (2 | 3, Kind::Dio8 | Kind::Rl8) if usize::from(x) < BRIDGES => {
                        let mine = if o >> 4 == 2 { &mut ahead } else { &mut back };
                        once(*mine >> x & 1 == 1 || halves >> (2 * x) & 3 != 0)?;
                        *mine |= 1 << x;
                        if o >> 4 == 2 { Out::Ahead(x) } else { Out::Back(x) }
                    }
                    (4, Kind::Ao8) if (1..=CURRENTS).contains(&usize::from(x)) => {
                        once(currents >> x & 1 == 1)?;
                        currents |= 1 << x;
                        Out::Current(x - 1)
                    }
                    _ => return Err(Wrong::Pin),
                };
            }
            s.modules[m] = Some(module);
        }
        Ok(s)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_board_of_the_factory_is_understood() {
        let text = include_str!("../../setup.csv");
        let mut n = 0;
        let module = include_str!("../../../../design/Modules/N21/setup.csv"); // N21 has an R1 too
        for line in text.lines().skip(1).chain(module.lines().skip(1)) {
            let words: Vec<u16> =
                line.rsplit(',').next().unwrap().split(' ').map(|w| u16::from_str_radix(w, 16).unwrap()).collect();
            let s = Setup::from_words(&words).unwrap_or_else(|e| panic!("{line}: {e:?}"));
            assert_eq!(s.silence_ms, 3000);
            assert!(s.modules.iter().flatten().count() >= 1);
            n += 1;
        }
        assert!(n >= 60, "{n} boards");
    }

    #[test]
    fn nonsense_is_refused() {
        let mut w = [0u16; 22];
        w[0] = MARK;
        w[1] = 30 << 8 | 2;
        w[2] = 0x0105;
        w[3] = 0x1001;
        w[12] = 0x0206;
        w[13] = 0x1100;
        assert!(Setup::from_words(&w).is_ok());
        assert_eq!(Setup::from_words(&w[..21]), Err(Wrong::Length));
        let mut v = w;
        v[0] = 0xFFFF;
        assert_eq!(Setup::from_words(&v), Err(Wrong::Mark));
        v = w;
        v[1] = 2;
        assert_eq!(Setup::from_words(&v), Err(Wrong::Time));
        v = w;
        v[12] = 0x0205;
        assert_eq!(Setup::from_words(&v), Err(Wrong::Address));
        v = w;
        v[13] = 0x1000;
        assert_eq!(Setup::from_words(&v), Err(Wrong::Twice));
        v = w;
        v[13] = 0x2000;
        assert_eq!(Setup::from_words(&v), Err(Wrong::Twice), "a bridge cannot be two switches and one motor");
        v = w;
        v[3] = 0x0021;
        assert_eq!(Setup::from_words(&v), Err(Wrong::Pin));
        v = w;
        v[2] = 0x0705;
        assert_eq!(Setup::from_words(&v), Err(Wrong::Kind));
    }
}
